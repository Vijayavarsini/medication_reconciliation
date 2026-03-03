from typing import List, Dict, Optional
import logging
import re
from itertools import combinations

from backend.app.utils.ddi_cache import ddi_cache
from backend.app.utils.drug_normalizer import normalize_drug
from backend.app.services.drug_knowledge_service import drug_knowledge_service

logger = logging.getLogger(__name__)


def _infer_clinical_effect(interaction_text: str) -> str:
    text = interaction_text.lower()

    keyword_effect_map = [
        ("bleed|hemorrhag", "increased bleeding risk"),
        ("bradycard|hypotension|arrhythm|qt", "cardiovascular instability (e.g., bradycardia, hypotension, or arrhythmia)"),
        ("sedat|respiratory depression|cns depression", "excess sedation and possible respiratory depression"),
        ("hyperkal|hypokal", "clinically significant potassium imbalance"),
        ("renal|nephro", "worsening renal function or nephrotoxicity"),
        ("hepatic|liver|hepatotox", "hepatic injury or liver function worsening"),
        ("hypogly|hypergly", "glucose dysregulation (hypoglycemia or hyperglycemia)"),
        ("serotonin", "serotonin toxicity"),
        ("seizure|convuls", "increased seizure risk"),
        ("reduced efficacy|treatment failure|decreased effect", "reduced therapeutic efficacy or treatment failure"),
    ]

    for pattern, effect in keyword_effect_map:
        if re.search(pattern, text):
            return effect

    return "possible toxicity or reduced treatment efficacy requiring close clinical monitoring"


def _extract_supporting_snippets(interactions: List[str], counterparty_drug: str, max_snippets: int = 2) -> List[str]:
    snippets: List[str] = []
    if not interactions:
        return snippets

    token = (counterparty_drug or "").strip().split()[0].upper() if counterparty_drug else ""
    for raw in interactions:
        if len(snippets) >= max_snippets:
            break
        text = str(raw or "").strip()
        if not text:
            continue

        upper_text = text.upper()
        if token and token not in upper_text:
            continue

        compact = re.sub(r"\s+", " ", text)
        if len(compact) > 220:
            compact = compact[:217].rstrip() + "..."
        snippets.append(compact)

    return snippets


def build_openfda_ddi_evidence(
    drug_a: str,
    drug_b: str,
    interactions_a: List[str],
    interactions_b: List[str],
    boxed_a: Optional[List[str]] = None,
    boxed_b: Optional[List[str]] = None,
    insufficient_data: bool = False,
) -> str:
    if insufficient_data:
        return (
            "Why dangerous: OpenFDA interaction data is incomplete for one or both drugs, "
            "so a harmful interaction cannot be safely excluded. "
            "Clinical effect: Uncertain clinical impact; monitor closely for unexpected adverse effects and treatment failure."
        )

    has_boxed_warning = bool(boxed_a or boxed_b)
    danger_reason = (
        "One or both drugs have boxed warnings and interaction-language overlap in OpenFDA labeling, "
        "indicating a higher-risk combination."
        if has_boxed_warning
        else "Both drugs contain interaction-language overlap in OpenFDA labeling, suggesting clinically meaningful co-administration risk."
    )

    interaction_text = " ".join((interactions_a or []) + (interactions_b or []))
    clinical_effect = _infer_clinical_effect(interaction_text)

    summary = (
        f"Why dangerous: {danger_reason} "
        f"Clinical effect: May cause {clinical_effect} when {drug_a} and {drug_b} are used together."
    )

    snippets_a = _extract_supporting_snippets(interactions_a, drug_b)
    snippets_b = _extract_supporting_snippets(interactions_b, drug_a)

    supporting_points: List[str] = []
    for idx, snippet in enumerate(snippets_a, start=1):
        supporting_points.append(f"OpenFDA {drug_a} interaction excerpt {idx}: {snippet}")
    for idx, snippet in enumerate(snippets_b, start=1):
        supporting_points.append(f"OpenFDA {drug_b} interaction excerpt {idx}: {snippet}")

    if boxed_a:
        supporting_points.append(f"OpenFDA {drug_a} includes boxed warning language relevant to interaction risk.")
    if boxed_b:
        supporting_points.append(f"OpenFDA {drug_b} includes boxed warning language relevant to interaction risk.")

    if not supporting_points:
        return summary

    return summary + " Supporting OpenFDA detail: " + " ".join(supporting_points)


def check_ddi_pair(drug_a: str, drug_b: str) -> Optional[Dict]:
    """
    Check for drug-drug interactions between two medications.
    Uses OpenFDA label sections only (cached via drug knowledge service).

    This implementation:
    1. Checks cache first
    2. Pulls OpenFDA interaction and boxed warning sections
    3. Applies conservative mention-based interaction detection

    Returns:
        Dictionary with interaction details if found or if data is insufficient:
            {
                "drug_a": "...",
                "drug_b": "...",
                "risk": "High|Medium|Unknown",
                "source": "OpenFDA",
                "evidence": "..."
            }
        None if no interaction found despite sufficient data.
    """

    if not drug_a or not drug_b:
        return None

    # Normalize drug names for consistent lookups
    drug_a_norm = normalize_drug(drug_a)
    drug_b_norm = normalize_drug(drug_b)

    # Check cache first - if entry exists (even if None), return it
    if ddi_cache.is_cached(drug_a_norm, drug_b_norm):
        return ddi_cache.get(drug_a_norm, drug_b_norm)

    # Get OpenFDA safety profiles
    profile_a = drug_knowledge_service.get_medication_safety_profile(drug_a_norm)
    profile_b = drug_knowledge_service.get_medication_safety_profile(drug_b_norm)

    interactions_a = profile_a.get("drug_interactions", [])
    interactions_b = profile_b.get("drug_interactions", [])
    boxed_a = profile_a.get("boxed_warning", [])
    boxed_b = profile_b.get("boxed_warning", [])

    # Return explicit unknown risk when OpenFDA interaction data is insufficient
    if not interactions_a or not interactions_b:
        alert = {
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": "Unknown",
            "source": "OpenFDA",
            "evidence": build_openfda_ddi_evidence(
                drug_a=drug_a,
                drug_b=drug_b,
                interactions_a=interactions_a,
                interactions_b=interactions_b,
                boxed_a=boxed_a,
                boxed_b=boxed_b,
                insufficient_data=True,
            ),
        }
        ddi_cache.set(drug_a_norm, drug_b_norm, alert)
        return alert

    # Check if drugs mention each other (simple text-based heuristic)
    text_a = " ".join(interactions_a).upper()
    text_b = " ".join(interactions_b).upper()

    # Check for explicit mentions of the other drug
    if (
        drug_b_norm in text_a
        or drug_b_norm.split()[0] in text_a
        or drug_a_norm in text_b
        or drug_a_norm.split()[0] in text_b
    ):
        alert = {
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": "High" if boxed_a or boxed_b else "Medium",
            "source": "OpenFDA",
            "evidence": build_openfda_ddi_evidence(
                drug_a=drug_a,
                drug_b=drug_b,
                interactions_a=interactions_a,
                interactions_b=interactions_b,
                boxed_a=boxed_a,
                boxed_b=boxed_b,
            ),
        }
        ddi_cache.set(drug_a_norm, drug_b_norm, alert)
        return alert

    # No evidence of interaction between these drugs
    ddi_cache.set(drug_a_norm, drug_b_norm, None)
    return None


def check_all_ddi_pairs(medications: List[str]) -> List[Dict]:
    """
    Generates pairwise combinations and validates them via OpenFDA label data.
    
    Args:
        medications: List of drug names to check
    
    Returns:
        List of interaction alerts found
    """

    alerts = []

    for drug_a, drug_b in combinations(medications, 2):
        try:
            result = check_ddi_pair(drug_a, drug_b)
            if result:
                alerts.append(result)
        except Exception as e:
            logger.error(f"❌ DDI check failed for pair {drug_a}/{drug_b}: {e}")
            # Continue processing other pairs even if one fails
            continue

    return alerts