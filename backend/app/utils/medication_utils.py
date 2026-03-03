def normalize_drug_name(drug: str) -> str:
    """
    Normalize medication names for comparison
    """
    return drug.upper().strip()