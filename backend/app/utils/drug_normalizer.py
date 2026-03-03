import json
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

import requests


_rxnorm_cache = {}
_normalization_cache = {}
CACHE_FILE = Path("backend/app/data/cache/drug_normalization_cache.json")
CACHE_TTL_HOURS = 24

ABBREVIATION_MAP = {
    "apap": "acetaminophen",
    "asa": "aspirin",
    "hctz": "hydrochlorothiazide",
    "ntg": "nitroglycerin",
    "met": "metformin",
}

BRAND_GENERIC_MAP = {
    "tylenol": "acetaminophen",
    "panadol": "acetaminophen",
    "advil": "ibuprofen",
    "motrin": "ibuprofen",
    "aleve": "naproxen",
    "glucophage": "metformin",
    "lipitor": "atorvastatin",
    "zocor": "simvastatin",
    "norvasc": "amlodipine",
    "zestril": "lisinopril",
    "prinivil": "lisinopril",
    "lasix": "furosemide",
    "coumadin": "warfarin",
    "eliquis": "apixaban",
    "xarelto": "rivaroxaban",
    "plavix": "clopidogrel",
    "amaryl": "glimepiride",
    "augmentin": "amoxicillin clavulanate",
}

GENERIC_CANONICAL = set(BRAND_GENERIC_MAP.values())
NON_MEDICATION_TERMS = {
    "bag",
    "bags",
    "syringe",
    "syringes",
}


def _ensure_cache_loaded() -> None:
    if _normalization_cache:
        return

    if not CACHE_FILE.exists():
        return

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file_handle:
            cached = json.load(file_handle)
            if isinstance(cached, dict):
                _normalization_cache.update(cached)
    except Exception:
        return


def _save_cache() -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as file_handle:
        json.dump(_normalization_cache, file_handle, indent=2)


def _is_cache_expired(timestamp: str) -> bool:
    try:
        created_at = datetime.fromisoformat(timestamp)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - created_at > timedelta(hours=CACHE_TTL_HOURS)
    except Exception:
        return True


def _canonicalize_text(raw_value: str) -> str:
    cleaned = raw_value.lower().strip()
    cleaned = re.sub(r"\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\b(\d+\s*(mg|mcg|g|ml|iu))\b", " ", cleaned)
    cleaned = re.sub(r"\b(tab|tabs|tablet|tablets|cap|caps|capsule|capsules|inj|injection|syrup|solution)\b", " ", cleaned)
    cleaned = re.sub(r"\b(bag|bags|syringe|syringes)\b", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _expand_abbreviations(text: str) -> str:
    tokens = text.split()
    expanded = [ABBREVIATION_MAP.get(token, token) for token in tokens]
    return " ".join(expanded)


def _is_non_medication_name(canonical_name: str) -> bool:
    normalized = (canonical_name or "").strip().lower()
    if not normalized:
        return True

    if normalized in NON_MEDICATION_TERMS:
        return True

    if normalized.startswith("sterile water"):
        return True

    return False


def _best_local_match(candidate: str) -> tuple[str, float, str]:
    if candidate in BRAND_GENERIC_MAP:
        generic = BRAND_GENERIC_MAP[candidate]
        return generic, 0.98, generic

    if candidate in GENERIC_CANONICAL:
        return candidate, 0.95, candidate

    choices = list(BRAND_GENERIC_MAP.keys()) + list(GENERIC_CANONICAL)
    best_name = ""
    best_score = 0.0

    for choice in choices:
        score = SequenceMatcher(None, candidate, choice).ratio()
        if score > best_score:
            best_score = score
            best_name = choice

    if best_score >= 0.90:
        if best_name in BRAND_GENERIC_MAP:
            generic = BRAND_GENERIC_MAP[best_name]
            return generic, round(0.70 + (best_score * 0.25), 3), generic
        return best_name, round(0.70 + (best_score * 0.25), 3), best_name

    return "", 0.0, ""


def _query_openfda(drug_query: str) -> tuple[str, str, float]:
    search = f'openfda.brand_name:"{drug_query}"+openfda.generic_name:"{drug_query}"'
    response = requests.get(
        "https://api.fda.gov/drug/label.json",
        params={"search": search, "limit": 1},
        timeout=4,
    )
    response.raise_for_status()

    payload = response.json()
    result = payload.get("results", [{}])[0]
    openfda = result.get("openfda", {})

    generic = (openfda.get("generic_name") or [""])[0].strip().lower()
    ingredient = (openfda.get("substance_name") or [generic or drug_query])[0].strip().lower()

    if generic:
        return generic, ingredient or generic, 0.88

    if ingredient:
        return ingredient, ingredient, 0.80

    return "", "", 0.0


def normalize_drug_name(raw_input: str) -> dict:
    if raw_input is None:
        return {
            "standardized_name": "",
            "active_ingredient": "",
            "matched_confidence": 0.0,
        }

    raw_text = str(raw_input).strip()
    if not raw_text:
        return {
            "standardized_name": "",
            "active_ingredient": "",
            "matched_confidence": 0.0,
        }

    canonical = _expand_abbreviations(_canonicalize_text(raw_text))

    if _is_non_medication_name(canonical):
        return {
            "standardized_name": "",
            "active_ingredient": "",
            "matched_confidence": 0.0,
        }

    _ensure_cache_loaded()
    cache_entry = _normalization_cache.get(canonical)
    if cache_entry and not _is_cache_expired(cache_entry.get("timestamp", "")):
        return cache_entry["result"]

    standardized_name, confidence, active_ingredient = _best_local_match(canonical)

    if not standardized_name:
        rxnorm_name = get_rxnorm_name(canonical)
        if rxnorm_name:
            standardized_name = rxnorm_name.lower()
            active_ingredient = standardized_name
            confidence = max(confidence, 0.78)

    if confidence < 0.85:
        try:
            fda_name, fda_ingredient, fda_confidence = _query_openfda(canonical)
            if fda_name and fda_confidence >= confidence:
                standardized_name = fda_name
                active_ingredient = fda_ingredient or fda_name
                confidence = fda_confidence
        except Exception:
            pass

    if not standardized_name:
        standardized_name = canonical or raw_text.lower()
        active_ingredient = standardized_name
        confidence = 0.35

    result = {
        "standardized_name": standardized_name.upper(),
        "active_ingredient": active_ingredient.upper(),
        "matched_confidence": round(float(confidence), 3),
    }

    _normalization_cache[canonical] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "result": result,
    }
    try:
        _save_cache()
    except Exception:
        pass

    return result


def normalize_drug(drug_name: str) -> str:
    if not drug_name:
        return ""
    return normalize_drug_name(drug_name)["standardized_name"]


def get_rxnorm_name(drug_name: str) -> Optional[str]:
    if not drug_name:
        return None

    normalized = _canonicalize_text(drug_name)
    if normalized in _rxnorm_cache:
        return _rxnorm_cache[normalized]

    try:
        response = requests.get(
            "https://rxnav.nlm.nih.gov/REST/drugs.json",
            params={"name": drug_name},
            timeout=3,
        )
        response.raise_for_status()
        data = response.json()

        if data.get("drugGroup") and data["drugGroup"].get("conceptGroup"):
            for group in data["drugGroup"]["conceptGroup"]:
                if group.get("tty") == "IN":
                    concept = group.get("conceptProperties", [{}])[0]
                    generic_name = concept.get("name", "").strip().upper()
                    if generic_name:
                        _rxnorm_cache[normalized] = generic_name
                        return generic_name

        _rxnorm_cache[normalized] = ""
        return None
    except Exception:
        _rxnorm_cache[normalized] = ""
        return None