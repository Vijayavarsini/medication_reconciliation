import os
import re
import logging
import hashlib
from functools import lru_cache
from typing import Dict, List

import httpx

from backend.app.config import (
    DDI_GROQ_MAX_CHARS,
    DDI_GROQ_MIN_WORDS,
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_TIMEOUT_SECONDS,
)


DEFAULT_MODEL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "model_artifacts",
    "t5_small_explanation_rewriter",
)

logger = logging.getLogger(__name__)


RISK_PATTERNS = [
    r"\bhigh[-\s]?risk\b",
    r"\bmedium[-\s]?risk\b",
    r"\blow[-\s]?risk\b",
    r"\bcontraindicat(?:ed|ion)\b",
    r"\bsevere interaction\b",
    r"\bmajor interaction\b",
    r"\bcritical warning\b",
]


ROLE_GUIDANCE = {
    "patient": "Use simple language, short sentences, and avoid clinical jargon.",
    "pharmacist": "Use medication-focused terminology and include verification-oriented detail.",
    "doctor": "Use concise clinical language and decision-support framing.",
}

DDI_ROLE_SYSTEM_PROMPTS = {
    "doctor": (
        "You are a clinical medication safety assistant for physicians. "
        "Rewrite the provided interaction evidence into a concise clinical summary. "
        "Do not remove or alter core facts about mechanism, severity, major risks, or management/monitoring guidance. "
        "Do not add new medical claims. Keep language direct and decision-support oriented."
    ),
    "pharmacist": (
        "You are a clinical medication safety assistant for pharmacists. "
        "Rewrite the provided interaction evidence into clear, practical pharmacy guidance. "
        "Do not remove or alter core facts about mechanism, severity, major risks, or management/monitoring guidance. "
        "Do not add new medical claims. Prefer plain but clinically accurate wording."
    ),
}



_FORMAT_CACHE: Dict[str, str] = {}


def _cache_key(explanation: str, target_role: str) -> str:
    digest = hashlib.sha256(explanation.encode("utf-8", errors="ignore")).hexdigest()
    return f"{target_role}:{digest}"


def _clean_text(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def sanitize_text_for_external_llm(text: str) -> str:
    if not text:
        return ""

    sanitized = str(text)
    sanitized = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED_EMAIL]", sanitized)
    sanitized = re.sub(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", "[REDACTED_PHONE]", sanitized)
    sanitized = re.sub(r"\b\d{2,4}[-/]\d{1,2}[-/]\d{1,4}\b", "[REDACTED_DATE]", sanitized)
    sanitized = re.sub(r"\b\d{7,}\b", "[REDACTED_ID]", sanitized)
    return sanitized.strip()


def _should_format_with_groq(explanation: str, target_role: str) -> bool:
    if target_role not in {"doctor", "pharmacist"}:
        return False
    if not GROQ_API_KEY:
        return False
    if not explanation:
        return False

    word_count = len(explanation.split())

    if target_role == "doctor":
        return word_count >= DDI_GROQ_MIN_WORDS

    has_alnum = bool(re.search(r"[A-Za-z0-9]", explanation))
    return has_alnum and word_count >= 3


def _build_ddi_role_prompt(explanation: str, target_role: str) -> List[Dict[str, str]]:
    return [
        {"role": "system", "content": DDI_ROLE_SYSTEM_PROMPTS[target_role]},
        {
            "role": "user",
            "content": (
                "Rewrite this DDI evidence for the specified role while preserving critical clinical content:\n\n"
                f"{explanation}"
            ),
        },
    ]


async def _call_groq_chat(messages: List[Dict[str, str]]) -> str:
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 350,
    }
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=GROQ_TIMEOUT_SECONDS) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    return content.strip() if isinstance(content, str) else ""


async def format_ddi_explanation_for_role(explanation: str, target_role: str) -> str:
    cleaned = _clean_text(explanation or "")
    if not cleaned:
        return cleaned

    cache_key = _cache_key(cleaned, target_role)

    if not _should_format_with_groq(cleaned, target_role):
        return _FORMAT_CACHE.get(cache_key, cleaned)

    sanitized = sanitize_text_for_external_llm(cleaned)
    bounded = sanitized[:DDI_GROQ_MAX_CHARS].strip()
    if not bounded:
        return _FORMAT_CACHE.get(cache_key, cleaned)

    try:
        messages = _build_ddi_role_prompt(bounded, target_role)
        rewritten = await _call_groq_chat(messages)
        if rewritten:
            _FORMAT_CACHE[cache_key] = rewritten
            return rewritten
        return _FORMAT_CACHE.get(cache_key, cleaned)
    except Exception as exc:
        logger.warning("Groq role formatting failed; using cached/raw evidence: %s", exc)
        return _FORMAT_CACHE.get(cache_key, cleaned)


def mask_clinical_risk_logic(text: str) -> str:
    masked = text or ""
    for pattern in RISK_PATTERNS:
        masked = re.sub(pattern, "[CLINICAL_RISK_LOGIC]", masked, flags=re.IGNORECASE)
    return masked


def build_prompt(
    normalized_explanation: str,
    target_role: str,
    style_constraints: List[str],
) -> str:
    constraints = "; ".join(style_constraints) if style_constraints else "Keep the message clear and safe."
    role_note = ROLE_GUIDANCE.get(target_role, ROLE_GUIDANCE["patient"])
    masked_explanation = mask_clinical_risk_logic(normalized_explanation)

    return (
        "rewrite_task: Rewrite the medication safety explanation for a target role. "
        f"target_role: {target_role}. "
        f"role_guidance: {role_note} "
        f"style_constraints: {constraints} "
        f"input_explanation: {masked_explanation}"
    )


@lru_cache(maxsize=1)
def _load_model_assets(model_dir: str = DEFAULT_MODEL_DIR):
    if not os.path.isdir(model_dir):
        raise FileNotFoundError(
            f"Fine-tuned model directory not found: {model_dir}. "
            "Run preprocessing and training scripts first."
        )

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_dir)
    return tokenizer, model


def generate_rewritten_explanation(
    normalized_explanation: str,
    target_role: str,
    style_constraints: List[str],
    model_dir: str = DEFAULT_MODEL_DIR,
) -> Dict[str, object]:
    prompt = build_prompt(normalized_explanation, target_role, style_constraints)
    tokenizer, model = _load_model_assets(model_dir)

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=256,
    )

    outputs = model.generate(
        **inputs,
        max_length=196,
        num_beams=4,
        early_stopping=True,
    )
    rewritten_text = tokenizer.decode(outputs[0], skip_special_tokens=True).strip()

    return {
        "rewritten_explanation": rewritten_text,
        "target_role": target_role,
        "applied_style_constraints": style_constraints,
        "prompt_used": prompt,
        "masked_clinical_logic_applied": True,
    }
