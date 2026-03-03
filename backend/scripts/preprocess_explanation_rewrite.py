import json
import os
from typing import Dict, List

from backend.app.services.explanation_rewrite_service import build_prompt


ARTIFACT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "app",
    "data",
    "model_artifacts",
)


def _mock_records() -> List[Dict[str, object]]:
    return [
        {
            "normalized_explanation": "High-risk interaction identified between warfarin and heparin; immediate verification needed.",
            "target_role": "patient",
            "style_constraints": ["plain language", "max 2 sentences"],
            "target_text": "Your medicines may not be safe together, so your care team needs to review them right away.",
        },
        {
            "normalized_explanation": "High-risk interaction identified between warfarin and heparin; immediate verification needed.",
            "target_role": "pharmacist",
            "style_constraints": ["concise", "include verification step"],
            "target_text": "Potential major interaction between warfarin and heparin; verify orders and anticoagulation monitoring plan immediately.",
        },
        {
            "normalized_explanation": "High-risk interaction identified between warfarin and heparin; immediate verification needed.",
            "target_role": "doctor",
            "style_constraints": ["clinical tone", "decision support"],
            "target_text": "Potential critical anticoagulant interaction (warfarin + heparin); immediate clinical reconciliation and risk-benefit reassessment advised.",
        },
        {
            "normalized_explanation": "Dose discrepancy for lisinopril detected across transitions; context verification incomplete.",
            "target_role": "patient",
            "style_constraints": ["empathetic", "simple wording"],
            "target_text": "There is a difference in your blood pressure medicine dose, and your team is double-checking the correct amount.",
        },
        {
            "normalized_explanation": "Dose discrepancy for lisinopril detected across transitions; context verification incomplete.",
            "target_role": "pharmacist",
            "style_constraints": ["medication safety", "actionable"],
            "target_text": "Lisinopril dose mismatch detected during transition; perform medication history reconciliation and confirm active dose with prescriber.",
        },
        {
            "normalized_explanation": "Dose discrepancy for lisinopril detected across transitions; context verification incomplete.",
            "target_role": "doctor",
            "style_constraints": ["brief", "clinical"],
            "target_text": "Lisinopril transition-dose discrepancy with incomplete context; validate intended regimen and update reconciliation record.",
        },
    ]


def build_dataset(records: List[Dict[str, object]]) -> List[Dict[str, str]]:
    dataset = []
    for row in records:
        prompt = build_prompt(
            normalized_explanation=str(row["normalized_explanation"]),
            target_role=str(row["target_role"]),
            style_constraints=list(row.get("style_constraints", [])),
        )
        dataset.append(
            {
                "input_text": prompt,
                "target_text": str(row["target_text"]),
            }
        )
    return dataset


def persist_dataset(dataset: List[Dict[str, str]]) -> None:
    os.makedirs(ARTIFACT_DIR, exist_ok=True)

    split = max(1, int(len(dataset) * 0.8))
    train_data = dataset[:split]
    valid_data = dataset[split:]

    train_path = os.path.join(ARTIFACT_DIR, "explanation_rewrite_train.jsonl")
    valid_path = os.path.join(ARTIFACT_DIR, "explanation_rewrite_valid.jsonl")

    with open(train_path, "w", encoding="utf-8") as train_file:
        for row in train_data:
            train_file.write(json.dumps(row) + "\n")

    with open(valid_path, "w", encoding="utf-8") as valid_file:
        for row in valid_data:
            valid_file.write(json.dumps(row) + "\n")

    print(f"Saved train data: {train_path} ({len(train_data)} rows)")
    print(f"Saved valid data: {valid_path} ({len(valid_data)} rows)")


if __name__ == "__main__":
    records = _mock_records()
    dataset = build_dataset(records)
    persist_dataset(dataset)
