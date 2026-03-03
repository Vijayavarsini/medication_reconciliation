import re
from itertools import combinations
from typing import Dict, List, Optional, Set, Tuple

import requests

from backend.app.services.drug_knowledge_service import drug_knowledge_service
from backend.app.utils.data_loader import load_diagnoses, load_patients
from backend.app.utils.drug_normalizer import normalize_drug


SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1}

CONDITION_CODE_RULES = {
    "renal_impairment": ("584", "585", "586", "N17", "N18", "N19"),
    "bleeding_risk": ("287", "286", "K92", "R58"),
    "diabetes": ("250", "E10", "E11"),
}

DRUG_DISEASE_RULES = {
    "NSAID": {
        "drugs": {"IBUPROFEN", "NAPROXEN", "KETOROLAC", "DICLOFENAC"},
        "conflicts": {
            "renal_impairment": {
                "severity": "high",
                "message": "NSAID use can worsen renal function",
            },
            "bleeding_risk": {
                "severity": "high",
                "message": "NSAID use can increase bleeding risk",
            },
        },
    },
    "METFORMIN": {
        "drugs": {"METFORMIN"},
        "conflicts": {
            "renal_impairment": {
                "severity": "high",
                "message": "Metformin with renal impairment increases lactic acidosis risk",
            }
        },
    },
    "WARFARIN": {
        "drugs": {"WARFARIN"},
        "conflicts": {
            "bleeding_risk": {
                "severity": "high",
                "message": "Warfarin may significantly increase bleeding risk",
            }
        },
    },
}

AGE_DOSE_RULES = {
    "IBUPROFEN": {"senior_age": 65, "max_daily_mg": 1200, "severity": "medium"},
    "ASPIRIN": {"senior_age": 65, "max_daily_mg": 325, "severity": "medium"},
    "WARFARIN": {"senior_age": 65, "max_daily_mg": 5, "severity": "high"},
}


def _extract_dose_mg(dose_text: str) -> Optional[float]:
    if not dose_text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*mg", dose_text.lower())
    if not match:
        return None
    try:
        return float(match.group(1))
    except Exception:
        return None


def _lookup_patient_age(subject_id: int) -> Optional[int]:
    patients_df = load_patients()
    selected = patients_df[patients_df["subject_id"] == subject_id]
    if selected.empty:
        return None
    return int(selected.iloc[0]["anchor_age"])


def _lookup_conditions(subject_id: int, hadm_id: int) -> Set[str]:
    diagnoses_df = load_diagnoses()
    selected = diagnoses_df[
        (diagnoses_df["subject_id"] == subject_id)
        & (diagnoses_df["hadm_id"] == hadm_id)
    ]
    if selected.empty:
        return set()

    conditions = set()
    for code in selected["icd_code"].fillna("").astype(str).str.upper():
        for condition_name, prefixes in CONDITION_CODE_RULES.items():
            if any(code.startswith(prefix) for prefix in prefixes):
                conditions.add(condition_name)
    return conditions


def _build_openfda_warning(drug_name: str, error_message: str) -> Dict:
    return {
        "alert_type": "system_warning",
        "severity": "low",
        "title": f"OpenFDA lookup unavailable for {drug_name}",
        "drugs": [drug_name],
        "condition": None,
        "evidence": error_message,
        "source": "OpenFDA",
    }


def _check_openfda_availability(drug_name: str) -> Optional[Dict]:
    try:
        response = requests.get(
            "https://api.fda.gov/drug/label.json",
            params={"search": f"openfda.generic_name:{drug_name}", "limit": 1},
            timeout=4,
        )
        response.raise_for_status()
        return None
    except Exception as exc:
        return _build_openfda_warning(drug_name, f"OpenFDA request failed: {str(exc)}")


def _check_ddi_pair_openfda(drug_a: str, drug_b: str) -> Optional[Dict]:
    """
    Check for drug-drug interactions using OpenFDA data only.
    Returns interaction details if both drugs have known interactions mentioning each other.
    """
    if not drug_a or not drug_b:
        return None
    
    drug_a_upper = drug_a.upper().strip()
    drug_b_upper = drug_b.upper().strip()
    
    # Get OpenFDA interaction data for both drugs
    safety_a = drug_knowledge_service.get_medication_safety_profile(drug_a_upper)
    safety_b = drug_knowledge_service.get_medication_safety_profile(drug_b_upper)
    
    interactions_a = safety_a.get("drug_interactions", [])
    interactions_b = safety_b.get("drug_interactions", [])
    
    # If either drug has no interaction data, return None
    if not interactions_a or not interactions_b:
        return None
    
    # Check if drugs mention each other using word boundaries
    text_a = " ".join(interactions_a).upper()
    text_b = " ".join(interactions_b).upper()
    
    def mentions_drug(text: str, drug_name: str) -> bool:
        escaped = re.escape(drug_name)
        pattern = rf"\b{escaped}\b"
        return re.search(pattern, text) is not None
    
    # Check for explicit mentions in interaction text
    if mentions_drug(text_a, drug_b_upper) or mentions_drug(text_b, drug_a_upper):
        risk = "High" if safety_a.get("boxed_warning", []) or safety_b.get("boxed_warning", []) else "Medium"
        return {
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": risk,
            "source": "OpenFDA",
            "evidence": f"OpenFDA labels indicate interaction between {drug_a} and {drug_b}"
        }
    
    return None


def _rule_based_ddi(drugs: List[str]) -> List[Dict]:
    alerts = []
    for drug_a, drug_b in combinations(sorted(set(drugs)), 2):
        ddi_result = _check_ddi_pair_openfda(drug_a, drug_b)
        if not ddi_result:
            continue

        severity = str(ddi_result.get("risk", "medium")).strip().lower()
        if severity not in {"high", "medium", "low"}:
            severity = "medium"

        alerts.append(
            {
                "alert_type": "drug_drug",
                "severity": severity,
                "title": f"Drug interaction: {drug_a} + {drug_b}",
                "drugs": [drug_a, drug_b],
                "condition": None,
                "evidence": ddi_result.get("evidence", "OpenFDA DDI detected"),
                "source": ddi_result.get("source", "OpenFDA"),
            }
        )
    return alerts


def _rule_based_drug_disease(drugs: List[str], conditions: Set[str]) -> List[Dict]:
    alerts = []
    for drug in drugs:
        normalized_drug = normalize_drug(drug)
        for rule in DRUG_DISEASE_RULES.values():
            if normalized_drug not in rule["drugs"]:
                continue
            for condition in conditions:
                conflict = rule["conflicts"].get(condition)
                if not conflict:
                    continue
                alerts.append(
                    {
                        "alert_type": "drug_disease",
                        "severity": conflict["severity"],
                        "title": f"Drug-disease conflict: {drug}",
                        "drugs": [drug],
                        "condition": condition,
                        "evidence": conflict["message"],
                        "source": "Rule-based clinical conflict table",
                    }
                )
    return alerts


def _rule_based_age_dose(drug_entries: List[Dict], patient_age: Optional[int]) -> List[Dict]:
    if patient_age is None:
        return []

    alerts = []
    for entry in drug_entries:
        drug_name = entry.get("name", "")
        dose_text = entry.get("dose", "") or ""
        normalized_drug = normalize_drug(drug_name)
        dose_rule = AGE_DOSE_RULES.get(normalized_drug)
        if not dose_rule:
            continue

        if patient_age < dose_rule["senior_age"]:
            continue

        dose_mg = _extract_dose_mg(dose_text)
        if dose_mg is None or dose_mg <= dose_rule["max_daily_mg"]:
            continue

        alerts.append(
            {
                "alert_type": "age_dose",
                "severity": dose_rule["severity"],
                "title": f"Age-based dose safety alert: {drug_name}",
                "drugs": [drug_name],
                "condition": f"age>={dose_rule['senior_age']}",
                "evidence": (
                    f"Dose {dose_mg} mg exceeds recommended threshold "
                    f"{dose_rule['max_daily_mg']} mg for older adults"
                ),
                "source": "Rule-based geriatric dosing table",
            }
        )
    return alerts


def _deduplicate_alerts(alerts: List[Dict]) -> List[Dict]:
    unique: Dict[Tuple, Dict] = {}
    for alert in alerts:
        key = (
            alert.get("alert_type"),
            tuple(sorted(alert.get("drugs", []))),
            alert.get("condition"),
            alert.get("title"),
        )
        existing = unique.get(key)
        if existing is None:
            unique[key] = alert
            continue

        if SEVERITY_RANK[alert["severity"]] > SEVERITY_RANK[existing["severity"]]:
            unique[key] = alert
    return list(unique.values())


def _severity_of(alerts: List[Dict]) -> str:
    if any(alert["severity"] == "high" for alert in alerts):
        return "high"
    if any(alert["severity"] == "medium" for alert in alerts):
        return "medium"
    return "low"


def _recommended_action(overall_severity: str) -> str:
    if overall_severity == "high":
        return "Immediate clinical review required. Consider modifying or holding high-risk medications."
    if overall_severity == "medium":
        return "Review regimen within current care cycle and monitor for adverse effects."
    return "No major interaction risks detected. Continue routine monitoring."


def run_drug_safety_detection(subject_id: int, hadm_id: int, medications: List[Dict]) -> Dict:
    medication_entries = [
        {
            "name": (item.get("name") or "").strip(),
            "dose": (item.get("dose") or "").strip(),
        }
        for item in medications
        if (item.get("name") or "").strip()
    ]
    drug_names = [entry["name"] for entry in medication_entries]

    conditions = _lookup_conditions(subject_id=subject_id, hadm_id=hadm_id)
    patient_age = _lookup_patient_age(subject_id=subject_id)

    ddi_alerts = _rule_based_ddi(drug_names)
    disease_alerts = _rule_based_drug_disease(drug_names, conditions)
    age_dose_alerts = _rule_based_age_dose(medication_entries, patient_age)

    openfda_warnings = []
    for drug_name in sorted(set(drug_names)):
        warning = _check_openfda_availability(drug_name)
        if warning:
            openfda_warnings.append(warning)

    all_alerts = _deduplicate_alerts(ddi_alerts + disease_alerts + age_dose_alerts)

    filtered_alerts = [
        alert for alert in all_alerts
        if alert["severity"] in {"high", "medium"}
    ]
    filtered_alerts.sort(
        key=lambda alert: SEVERITY_RANK[alert["severity"]],
        reverse=True,
    )

    interaction_details = filtered_alerts + openfda_warnings
    overall_severity = _severity_of(filtered_alerts if filtered_alerts else openfda_warnings)

    return {
        "severity": overall_severity,
        "interaction_details": interaction_details,
        "recommended_action": _recommended_action(overall_severity),
    }
