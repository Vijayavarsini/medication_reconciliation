from typing import List, Dict

THERAPEUTIC_CLASSES = {
    "NSAID": {
        "IBUPROFEN",
        "KETOROLAC",
        "NAPROXEN",
        "DICLOFENAC",
        "CELECOXIB"
    },
    "ACE_INHIBITOR": {
        "LISINOPRIL",
        "ENALAPRIL",
        "RAMIPRIL"
    },
    "BETA_BLOCKER": {
        "METOPROLOL",
        "PROPRANOLOL",
        "ATENOLOL"
    },
    "ANTICOAGULANT": {
        "HEPARIN",
        "WARFARIN",
        "ENOXAPARIN"
    }
}

CLASS_SEVERITY = {
    "NSAID": "Moderate",
    "ACE_INHIBITOR": "Moderate",
    "BETA_BLOCKER": "Moderate",
    "ANTICOAGULANT": "High"
}

def detect_therapeutic_duplications(medications: List[str]) -> List[Dict]:

    normalized = [m.upper() for m in medications]
    alerts = []

    for class_name, drug_set in THERAPEUTIC_CLASSES.items():
        drugs_in_class = list(set(normalized).intersection(drug_set))

        if len(drugs_in_class) > 1:
            risk_level = CLASS_SEVERITY.get(class_name, "Low")
            alerts.append({
                "therapeutic_class": class_name,
                "drugs": drugs_in_class,
                "risk": risk_level,
                "reason": f"Multiple drugs from {class_name} class detected"
            })

    return alerts
