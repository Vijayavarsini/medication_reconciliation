from datetime import datetime
from typing import Any


def _normalize_text(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def _normalize_medication_item(item: dict[str, Any]) -> dict[str, str]:
    return {
        "drug_name": (item.get("drug_name") or "").strip(),
        "dosage": (item.get("dosage") or "").strip(),
        "frequency": (item.get("frequency") or "").strip(),
    }


def _to_storage_key(subject_id: int, hadm_id: int) -> list[str]:
    return [str(subject_id), str(hadm_id), f"{subject_id}:{hadm_id}"]


async def _load_medications_for_case(collection, subject_id: int, hadm_id: int) -> list[dict[str, str]]:
    if collection is None:
        return []

    case_keys = _to_storage_key(subject_id, hadm_id)
    cursor = collection.find(
        {
            "$or": [
                {"subject_id": subject_id, "hadm_id": hadm_id},
                {"subject_id": str(subject_id), "hadm_id": str(hadm_id)},
                {"patient_id": {"$in": case_keys}},
            ]
        },
        {"_id": 0, "drug_name": 1, "dosage": 1, "frequency": 1, "updated_at": 1, "timestamp": 1},
    )
    rows = await cursor.to_list(length=1000)

    normalized: list[dict[str, str]] = []
    for row in rows:
        drug_name = (row.get("drug_name") or "").strip()
        if not drug_name:
            continue
        normalized.append(_normalize_medication_item(row))

    return normalized


def _merge_provider_sources(
    admission_medications: list[dict[str, str]],
    pharmacy_medications: list[dict[str, str]],
) -> list[dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}

    for item in admission_medications + pharmacy_medications:
        key = _normalize_text(item.get("drug_name", ""))
        if not key:
            continue

        if key not in merged:
            merged[key] = _normalize_medication_item(item)
            continue

        existing = merged[key]
        replacement = _normalize_medication_item(item)
        if replacement.get("dosage") and not existing.get("dosage"):
            merged[key] = replacement

    return list(merged.values())


def _build_medication_index(medications: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    index: dict[str, dict[str, str]] = {}
    for medication in medications:
        normalized_item = _normalize_medication_item(medication)
        key = _normalize_text(normalized_item["drug_name"])
        if not key:
            continue
        if key not in index:
            index[key] = normalized_item
    return index


def _build_discrepancy_signals(mismatches: list[dict[str, str]]) -> dict[str, dict[str, list[str]]]:
    missing: list[str] = []
    added: list[str] = []
    modified: list[str] = []

    for mismatch in mismatches:
        mismatch_type = mismatch["mismatch_type"]
        drug_name = mismatch["drug_name"]
        if mismatch_type == "missing_intake":
            missing.append(drug_name)
        elif mismatch_type == "extra_medication":
            added.append(drug_name)
        elif mismatch_type == "incorrect_dose":
            modified.append(drug_name)

    return {
        "changes": {
            "missing": missing,
            "added": added,
            "modified": modified,
        }
    }


def _resolve_adherence_risk(summary: dict[str, int]) -> str:
    if summary["incorrect_dose"] > 0:
        return "high"
    if summary["missing_intake"] >= 2:
        return "high"
    if summary["missing_intake"] == 1 or summary["extra_medication"] > 0:
        return "medium"
    return "low"


def run_patient_provider_alignment(
    subject_id: int,
    hadm_id: int,
    provider_medications: list[dict[str, Any]],
    patient_reported_medications: list[dict[str, Any]],
    provider_source: str = "admission+pharmacy",
) -> dict[str, Any]:
    provider_index = _build_medication_index(provider_medications)
    patient_index = _build_medication_index(patient_reported_medications)

    mismatches: list[dict[str, str]] = []

    for drug_key, provider_item in provider_index.items():
        patient_item = patient_index.get(drug_key)
        if patient_item is None:
            mismatches.append(
                {
                    "mismatch_type": "missing_intake",
                    "drug_name": provider_item["drug_name"],
                    "provider_dosage": provider_item.get("dosage") or None,
                    "patient_reported_dosage": None,
                    "detail": "Medication expected from provider list but absent in patient-reported list.",
                }
            )
            continue

        provider_dose = _normalize_text(provider_item.get("dosage", ""))
        patient_dose = _normalize_text(patient_item.get("dosage", ""))

        if provider_dose != patient_dose:
            mismatches.append(
                {
                    "mismatch_type": "incorrect_dose",
                    "drug_name": provider_item["drug_name"],
                    "provider_dosage": provider_item.get("dosage") or None,
                    "patient_reported_dosage": patient_item.get("dosage") or None,
                    "detail": "Medication present in both lists with dose mismatch.",
                }
            )

    for drug_key, patient_item in patient_index.items():
        if drug_key in provider_index:
            continue
        mismatches.append(
            {
                "mismatch_type": "extra_medication",
                "drug_name": patient_item["drug_name"],
                "provider_dosage": None,
                "patient_reported_dosage": patient_item.get("dosage") or None,
                "detail": "Patient-reported medication not found in provider list.",
            }
        )

    summary = {
        "missing_intake": sum(1 for mismatch in mismatches if mismatch["mismatch_type"] == "missing_intake"),
        "extra_medication": sum(1 for mismatch in mismatches if mismatch["mismatch_type"] == "extra_medication"),
        "incorrect_dose": sum(1 for mismatch in mismatches if mismatch["mismatch_type"] == "incorrect_dose"),
        "total_mismatches": len(mismatches),
    }

    return {
        "subject_id": subject_id,
        "hadm_id": hadm_id,
        "provider_source": provider_source,
        "mismatches": mismatches,
        "adherence_risk": _resolve_adherence_risk(summary),
        "mismatch_summary": summary,
        "discrepancy_signals": _build_discrepancy_signals(mismatches),
        "created_at": datetime.utcnow(),
    }


async def run_patient_provider_alignment_from_sources(
    subject_id: int,
    hadm_id: int,
    medication_admission_collection,
    medication_pharmacy_collection,
    medication_patient_reported_collection,
    provider_medications: list[dict[str, Any]] | None = None,
    patient_reported_medications: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    provider_list = provider_medications or []
    patient_list = patient_reported_medications or []

    if not provider_list:
        admission_medications = await _load_medications_for_case(
            medication_admission_collection,
            subject_id,
            hadm_id,
        )
        pharmacy_medications = await _load_medications_for_case(
            medication_pharmacy_collection,
            subject_id,
            hadm_id,
        )
        provider_list = _merge_provider_sources(admission_medications, pharmacy_medications)

    if not patient_list:
        patient_list = await _load_medications_for_case(
            medication_patient_reported_collection,
            subject_id,
            hadm_id,
        )

    return run_patient_provider_alignment(
        subject_id=subject_id,
        hadm_id=hadm_id,
        provider_medications=provider_list,
        patient_reported_medications=patient_list,
        provider_source="admission+pharmacy",
    )
