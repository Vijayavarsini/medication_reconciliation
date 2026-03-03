from collections import defaultdict

def detect_therapeutic_duplication(medications, drug_knowledge_service):

    class_map = defaultdict(list)

    for med in medications:
        profile = drug_knowledge_service.get_drug_profile(med)

        for cls in profile.get("pharmacologic_class", []):
            class_map[cls].append(med)

    alerts = []

    for cls, drugs in class_map.items():
        if len(drugs) > 1:
            alerts.append({
                "therapeutic_class": cls,
                "drugs": drugs,
                "risk": "Moderate",
                "reason": f"Multiple drugs in pharmacologic class: {cls}"
            })

    return alerts