import json
import logging
import os
import pickle
from functools import lru_cache
from typing import Any, Dict, List

import pandas as pd

from backend.app.config import READMISSION_MODEL_DIR
from backend.app.services.drug_knowledge_service import drug_knowledge_service
from backend.app.utils.data_loader import (
    load_admissions,
    load_prescriptions,
    load_patients,
)

logger = logging.getLogger(__name__)

@lru_cache(maxsize=1)
def _load_model_assets(model_dir: str = READMISSION_MODEL_DIR):
    if not os.path.isdir(model_dir):
        raise FileNotFoundError(
            f"Readmission model directory not found: {model_dir}. "
            "Run backend/scripts/train_readmission_model.py first."
        )

    model_path = os.path.join(model_dir, "model.pkl")
    scaler_path = os.path.join(model_dir, "scaler.pkl")
    metadata_path = os.path.join(model_dir, "model_metadata.json")

    with open(model_path, "rb") as f:
        model = pickle.load(f)
    with open(scaler_path, "rb") as f:
        scaler = pickle.load(f)
    with open(metadata_path, "r") as f:
        metadata = json.load(f)

    return model, scaler, metadata


def preload_readmission_model() -> None:
    try:
        _load_model_assets()
        logger.info("✓ Readmission risk model preloaded")
    except Exception as exc:
        logger.error(f"Failed to preload readmission model: {exc}")


def _encode_category(value: Any, classes: List[str]) -> int:
    value_str = str(value) if value is not None else ""
    if value_str in classes:
        return classes.index(value_str)
    return 0


def _count_openfda_high_risk_drugs(drug_names: List[Any]) -> int:
    high_risk_count = 0
    for drug_name in drug_names:
        normalized_name = str(drug_name).strip()
        if not normalized_name:
            continue
        try:
            profile = drug_knowledge_service.get_medication_safety_profile(
                normalized_name,
                allow_live_lookup=True,
            )
        except Exception as exc:
            logger.debug(f"OpenFDA lookup failed for '{normalized_name}': {exc}")
            continue

        has_boxed_warning = bool(profile.get("boxed_warning"))
        has_warnings = bool(profile.get("warnings"))
        if has_boxed_warning or has_warnings:
            high_risk_count += 1

    return high_risk_count


def predict_readmission_risk(subject_id: int, hadm_id: int) -> Dict[str, Any]:
    model, scaler, metadata = _load_model_assets()

    admissions = load_admissions()
    prescriptions = load_prescriptions()
    patients = load_patients()

    admission_row = admissions[
        (admissions["subject_id"] == subject_id)
        & (admissions["hadm_id"] == hadm_id)
    ]

    if admission_row.empty:
        raise ValueError("Admission not found")

    admission = admission_row.iloc[0]

    # Dates
    admittime = pd.to_datetime(admission.get("admittime"), errors="coerce", format="mixed")
    dischtime = pd.to_datetime(admission.get("dischtime"), errors="coerce", format="mixed")
    length_of_stay = 0
    if pd.notna(admittime) and pd.notna(dischtime):
        length_of_stay = int((dischtime - admittime).total_seconds() / (24 * 3600))
        if length_of_stay < 0:
            length_of_stay = 0

    # Patient demographics
    patient_row = patients[patients["subject_id"] == subject_id]
    if patient_row.empty:
        raise ValueError("Patient not found")

    patient = patient_row.iloc[0]
    age = int(patient.get("anchor_age", 0))
    gender_val = str(patient.get("gender", ""))
    gender = 1 if gender_val == "F" else 0

    # Medication features
    meds = prescriptions[
        (prescriptions["subject_id"] == subject_id)
        & (prescriptions["hadm_id"] == hadm_id)
    ]
    total_medications = len(meds)
    unique_drugs = meds["drug"].nunique() if len(meds) > 0 else 0
    avg_doses = 0
    if len(meds) > 0 and "doses_per_24_hrs" in meds.columns:
        avg_doses = float(meds["doses_per_24_hrs"].mean())
        if pd.isna(avg_doses):
            avg_doses = 0

    high_risk_drug_count = _count_openfda_high_risk_drugs(meds["drug"].tolist()) if len(meds) > 0 else 0

    polypharmacy = 1 if total_medications >= 5 else 0

    # Categorical encoding
    label_encoders = metadata.get("label_encoders", {})
    admission_type = _encode_category(admission.get("admission_type"), label_encoders.get("admission_type", []))
    insurance = _encode_category(admission.get("insurance"), label_encoders.get("insurance", []))
    race = _encode_category(admission.get("race"), label_encoders.get("race", []))

    feature_medians = metadata.get("feature_medians", {})

    feature_values = {
        "length_of_stay": length_of_stay,
        "admission_type": admission_type,
        "insurance": insurance,
        "race": race,
        "age": age,
        "gender": gender,
        "total_medications": total_medications,
        "unique_drugs": unique_drugs,
        "avg_doses_per_24h": avg_doses,
        "high_risk_drug_count": high_risk_drug_count,
        "polypharmacy": polypharmacy,
    }

    feature_names = metadata.get("feature_names", [])
    ordered_values = []
    for name in feature_names:
        value = feature_values.get(name)
        if value is None:
            value = feature_medians.get(name, 0)
        ordered_values.append(value)

    X = pd.DataFrame([ordered_values], columns=feature_names)
    X_scaled = scaler.transform(X)

    probability = float(model.predict_proba(X_scaled)[0][1])

    if probability >= 0.4:
        risk_level = "High"
    elif probability >= 0.2:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    risk_factors = []
    if age >= 65:
        risk_factors.append("Age ≥ 65")
    if polypharmacy == 1:
        risk_factors.append("Polypharmacy (≥5 medications)")
    if high_risk_drug_count > 0:
        risk_factors.append("High-risk medications present")

    los_median = feature_medians.get("length_of_stay", 0)
    if length_of_stay > los_median and los_median > 0:
        risk_factors.append("Long length of stay")

    if not risk_factors:
        risk_factors.append("Baseline readmission risk")

    deduped_factors = []
    seen_factors = set()
    for factor in risk_factors:
        key = factor.strip().lower() if isinstance(factor, str) else str(factor)
        if key in seen_factors:
            continue
        seen_factors.add(key)
        deduped_factors.append(factor)

    return {
        "risk_level": risk_level,
        "readmission_probability": probability,
        "risk_factors": deduped_factors,
    }
