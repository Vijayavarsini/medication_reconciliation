from typing import Dict, List, Set
from backend.app.utils.drug_normalizer import normalize_drug


def _normalized_medication_set(medications: List[str]) -> Set[str]:
    normalized: Set[str] = set()
    for medication in medications:
        normalized_name = normalize_drug(medication)
        if normalized_name:
            normalized.add(normalized_name)
    return normalized

def reconcile_medications(
    current_meds: List[str],
    previous_meds: List[str]
) -> dict:

    current_set = _normalized_medication_set(current_meds)
    previous_set = _normalized_medication_set(previous_meds)

    stopped = sorted(list(previous_set - current_set))
    started = sorted(list(current_set - previous_set))
    continued = sorted(list(current_set.intersection(previous_set)))

    return {
        "stopped": stopped,
        "started": started,
        "continued": continued,
        "cleaned_medications": sorted(list(current_set))
    }


def run_reconciliation_engine(pre_transition: List[dict], post_transition: List[dict]) -> dict:
    def normalize_text(value: str) -> str:
        return (value or "").strip().lower()

    def to_lookup(records: List[dict]) -> Dict[str, dict]:
        lookup: Dict[str, dict] = {}
        for record in records:
            normalized_name = normalize_drug(record.get("name", ""))
            if not normalized_name:
                continue
            normalized_record = {
                "name": record.get("name", "").strip(),
                "dose": record.get("dose", "").strip(),
                "frequency": record.get("frequency", "").strip(),
                "is_chronic": bool(record.get("is_chronic", False)),
            }
            lookup[normalized_name] = normalized_record
        return lookup

    pre_lookup = to_lookup(pre_transition)
    post_lookup = to_lookup(post_transition)

    pre_names = set(pre_lookup.keys())
    post_names = set(post_lookup.keys())

    missing = []
    for medication_name in sorted(pre_names - post_names):
        medication = pre_lookup[medication_name]
        if medication.get("is_chronic"):
            missing.append(medication)

    added = [post_lookup[name] for name in sorted(post_names - pre_names)]

    modified = []
    unchanged = []
    for medication_name in sorted(pre_names.intersection(post_names)):
        pre_med = pre_lookup[medication_name]
        post_med = post_lookup[medication_name]

        same_dose = normalize_text(pre_med.get("dose", "")) == normalize_text(post_med.get("dose", ""))
        same_frequency = normalize_text(pre_med.get("frequency", "")) == normalize_text(post_med.get("frequency", ""))

        if same_dose and same_frequency:
            unchanged.append(post_med)
        else:
            modified.append(
                {
                    "name": post_med.get("name") or pre_med.get("name"),
                    "pre_dose": pre_med.get("dose", ""),
                    "post_dose": post_med.get("dose", ""),
                    "pre_frequency": pre_med.get("frequency", ""),
                    "post_frequency": post_med.get("frequency", ""),
                }
            )

    return {
        "missing": missing,
        "added": added,
        "modified": modified,
        "unchanged": unchanged,
    }