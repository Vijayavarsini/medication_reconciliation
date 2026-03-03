from typing import List, Dict
from backend.app.services.drug_knowledge_service import drug_knowledge_service


def detect_ddi(medications: List[str]) -> List[Dict]:
    """
    Detect drug–drug interactions using cached OpenFDA knowledge.
    """
    alerts = []
    normalized_meds = {m.upper() for m in medications}

    for drug in normalized_meds:
        safety_profile = drug_knowledge_service.get_medication_safety_profile(drug)
        interactions = safety_profile.get("drug_interactions", [])
        boxed_warning = safety_profile.get("boxed_warning", [])

        if interactions:
            alerts.append({
                "drug": drug,
                "risk": "High" if boxed_warning else "Medium",
                "source": "OpenFDA",
                "explanation": interactions[:2]  # limit verbosity
            })

    return alerts