import re
from typing import List

from backend.app.services.drug_knowledge_service import drug_knowledge_service


def compute_risk_score(
    age: int,
    medications: List[str],
    duplicate_count: int,
    allow_live_lookup: bool = False
):
    score = 0
    factors = []

    medications = list({m for m in medications if m})

    if age >= 65:
        score += 2
        factors.append("Age ≥ 65")

    if len(medications) >= 5:
        score += 2
        factors.append("Polypharmacy (≥5 medications)")

    high_risk_found = {}  # dict to track drug -> reason
    interaction_texts = {}

    for medication in medications:
        safety_profile = drug_knowledge_service.get_medication_safety_profile(
            medication,
            allow_live_lookup=allow_live_lookup,
        )
        normalized_name = safety_profile.get("normalized_name") or str(medication).upper().strip()
        boxed_warning = safety_profile.get("boxed_warning", [])
        warnings = safety_profile.get("warnings", [])

        interaction_texts[normalized_name] = safety_profile.get("drug_interactions", [])

        # Determine reason for high-risk classification
        if boxed_warning or warnings:
            if boxed_warning:
                reason = "boxed warning"
            elif warnings:
                reason = "safety warnings"
            else:
                reason = "high-risk"
            
            high_risk_found[normalized_name] = reason

    if high_risk_found:
        score += len(high_risk_found) * 2
        # Emit one factor per high-risk drug with short explanation
        for drug_name in sorted(high_risk_found.keys()):
            reason = high_risk_found[drug_name]
            factors.append(f"High-risk: {drug_name} ({reason})")

    ddi_pairs = _detect_openfda_interactions(interaction_texts)
    ddi_count = len(ddi_pairs)
    if ddi_count > 0:
        score += ddi_count * 3
        factors.append("Drug-drug interactions detected")

    if duplicate_count > 0:
        score += duplicate_count
        factors.append("Duplicate therapies detected")

    if score >= 7:
        level = "High"
    elif score >= 4:
        level = "Medium"
    else:
        level = "Low"

    return {
        "level": level,
        "score": score,
        "factors": factors
    }


def _detect_openfda_interactions(interaction_texts: dict) -> List[tuple]:
    normalized_drugs = [name for name in interaction_texts.keys() if name]
    if len(normalized_drugs) < 2:
        return []

    ddi_pairs = set()

    for drug_name, interactions in interaction_texts.items():
        if not drug_name:
            continue

        text = " ".join([str(entry) for entry in interactions if entry]).upper()
        if not text:
            continue

        for other in normalized_drugs:
            if other == drug_name:
                continue

            if not interaction_texts.get(other):
                continue

            if _mentions_drug(text, other):
                ddi_pairs.add(tuple(sorted((drug_name, other))))

    return sorted(ddi_pairs)


def _mentions_drug(text: str, drug_name: str) -> bool:
    if not drug_name:
        return False

    escaped = re.escape(drug_name)
    pattern = rf"\b{escaped}\b"
    return re.search(pattern, text.upper()) is not None