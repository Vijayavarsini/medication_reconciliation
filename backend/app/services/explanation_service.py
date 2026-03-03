from typing import List


BLEEDING_KEYWORDS = [
    "bleed",
    "hemorrhage",
    "anticoagulant",
    "platelet",
    "INR"
]

HYPOGLYCEMIA_KEYWORDS = [
    "hypoglycemia",
    "low blood glucose",
    "insulin",
    "glucose monitoring"
]


def summarize_interaction_text(raw_text: str) -> str:
    """
    Converts long FDA interaction text into concise clinical summary.
    """

    text = raw_text.upper()

    # Bleeding risk detection
    if any(word.upper() in text for word in BLEEDING_KEYWORDS):
        return "Concurrent use may increase bleeding risk. Monitor coagulation parameters closely."

    # Hypoglycemia risk detection
    if any(word.upper() in text for word in HYPOGLYCEMIA_KEYWORDS):
        return "Concurrent use may increase risk of hypoglycemia. Monitor blood glucose levels."

    # Fallback
    return "Potential drug interaction detected. Clinical monitoring recommended."
