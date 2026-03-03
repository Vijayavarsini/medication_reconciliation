import re
from typing import Dict, List, Tuple

from backend.app.utils.drug_normalizer import normalize_drug


INTENTIONAL_PHRASES = {
    "missing": [
        "discontinued due to",
        "temporarily stopped",
        "held due to",
        "stopped because",
    ],
    "modified": [
        "dose adjusted because",
        "dose adjusted due to",
        "dose increased",
        "dose decreased",
        "titrated",
    ],
    "added": [
        "started due to",
        "initiated due to",
        "new medication",
        "started for",
    ],
}


def _canonical_text(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9\s]", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().upper()
    return cleaned


def _split_sentences(note_text: str) -> List[str]:
    chunks = re.split(r"[\n\.\!\?]+", note_text or "")
    return [chunk.strip() for chunk in chunks if chunk and chunk.strip()]


def _match_phrase(change_type: str, sentence: str) -> str:
    sentence_lower = sentence.lower()
    for phrase in INTENTIONAL_PHRASES.get(change_type, []):
        if phrase in sentence_lower:
            return phrase
    return ""


def _medication_mentioned(medication_name: str, sentence: str) -> bool:
    if not medication_name or not sentence:
        return False

    sentence_lower = sentence.lower()
    medication_lower = medication_name.lower().strip()
    if medication_lower in sentence_lower:
        return True

    normalized_medication = normalize_drug(medication_name)
    canonical_medication = _canonical_text(normalized_medication)
    canonical_sentence = _canonical_text(sentence)
    return bool(canonical_medication and canonical_medication in canonical_sentence)


def _extract_changes(reconciliation_output: Dict) -> List[Tuple[str, str]]:
    changes: List[Tuple[str, str]] = []

    for item in reconciliation_output.get("missing", []):
        changes.append(("missing", item.get("name", "").strip()))

    for item in reconciliation_output.get("added", []):
        changes.append(("added", item.get("name", "").strip()))

    for item in reconciliation_output.get("modified", []):
        changes.append(("modified", item.get("name", "").strip()))

    return [(change_type, medication_name) for change_type, medication_name in changes if medication_name]


def analyze_clinical_note(discharge_summary_text: str, reconciliation_output: Dict) -> Dict:
    sentences = _split_sentences(discharge_summary_text)
    changes = _extract_changes(reconciliation_output)

    intentional_changes = []
    unexplained_changes = []

    for change_type, medication_name in changes:
        matched_phrase = ""
        matched_sentence = ""

        for sentence in sentences:
            if not _medication_mentioned(medication_name, sentence):
                continue
            matched_phrase = _match_phrase(change_type, sentence)
            if matched_phrase:
                matched_sentence = sentence
                break

        if matched_phrase:
            intentional_changes.append(
                {
                    "medication_name": medication_name,
                    "change_type": change_type,
                    "reason": f"Matched phrase '{matched_phrase}' with medication mention in discharge summary",
                    "matched_phrase": matched_phrase,
                    "evidence_sentence": matched_sentence,
                }
            )
        else:
            unexplained_changes.append(
                {
                    "medication_name": medication_name,
                    "change_type": change_type,
                    "reason": "No intentional-change phrase matched with medication mention in discharge summary",
                    "matched_phrase": None,
                    "evidence_sentence": None,
                }
            )

    return {
        "intentional_changes": intentional_changes,
        "unexplained_changes": unexplained_changes,
    }
