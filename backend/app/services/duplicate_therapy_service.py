from typing import List, Dict
from collections import defaultdict
from backend.app.utils.drug_normalizer import normalize_drug

def detect_duplicate_therapy(medications: List[str]) -> List[Dict]:
    """
    Detect exact duplicate medications after normalization.
    """

    grouped = defaultdict(list)

    for med in medications:
        normalized_name = normalize_drug(med)
        if not normalized_name:
            continue
        grouped[normalized_name].append(str(med).strip().upper())

    duplicates = []

    for normalized_name, original_entries in grouped.items():
        if len(original_entries) <= 1:
            continue

        unique_drugs = list(dict.fromkeys(original_entries))
        duplicates.append({
            "therapeutic_class": normalized_name,
            "drugs": unique_drugs,
            "risk": "Moderate",
            "reason": f"Duplicate medication detected for {normalized_name}"
        })

    return duplicates