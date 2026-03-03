from functools import lru_cache
from typing import Optional

from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
import torch
import re

from backend.app.services.drug_knowledge_service import DrugKnowledgeService

MODEL_NAME = "t5-small"

@lru_cache(maxsize=1)
def get_t5_model_and_tokenizer():
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
    return tokenizer, model

def clean_html(text: str) -> str:
    # Remove HTML tags and excessive whitespace
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def generate_explanation(drug1: str, drug2: str, role: str, openfda_text: Optional[str]) -> str:
    if not openfda_text:
        return "No interaction data available from OpenFDA."
    cleaned_text = clean_html(openfda_text)
    if role == "doctor":
        return cleaned_text
    elif role == "pharmacist":
        prompt = f"simplify medical explanation: {cleaned_text}"
        tokenizer, model = get_t5_model_and_tokenizer()
        inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=256)
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_length=200,
                num_beams=4,
                early_stopping=True,
            )
        simplified = tokenizer.decode(outputs[0], skip_special_tokens=True)
        return simplified.strip()
    else:
        return "Invalid role. Must be 'doctor' or 'pharmacist'."

def get_interaction_explanation(drug1: str, drug2: str, role: str) -> str:
    # Fetch OpenFDA interaction text using DrugKnowledgeService
    service = DrugKnowledgeService()
    # This assumes a method get_interaction_text(drug1, drug2) exists or similar logic
    openfda_text = service.get_interaction_text(drug1, drug2)
    return generate_explanation(drug1, drug2, role, openfda_text)
