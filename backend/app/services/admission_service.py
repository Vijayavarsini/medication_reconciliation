from fastapi import HTTPException
from itertools import combinations
from datetime import datetime
import asyncio
import logging
import re
import time
from typing import Any, Dict, Iterable, Optional
import pandas as pd

from backend.app.utils.data_loader import (
    load_admissions,
    load_prescriptions,
    load_patients
)

from backend.app.services.reconciliation_service import reconcile_medications
from backend.app.services.risk_scoring import compute_risk_score
from backend.app.services.duplicate_therapy_service import detect_duplicate_therapy
from backend.app.services.therapeutic_class_service import detect_therapeutic_duplications
from backend.app.services.drug_knowledge_service import drug_knowledge_service
from backend.app.services.risk_prioritization_service import (
    run_risk_prioritization_engine,
    apply_alert_controls,
)
from backend.app.services.audit_service import audit_service
from backend.app.services.ddi_alert_service import ddi_alert_service
from backend.app.services.ddi_severity_service import build_openfda_ddi_evidence
from backend.app.services.readmission_risk_service import predict_readmission_risk
from backend.app.utils.drug_normalizer import normalize_drug
from backend.app.db.database import (
    reconciliation_collection,
    audit_collection,
    interaction_alerts_collection,
)

logger = logging.getLogger(__name__)


def _default_readmission_risk() -> Dict[str, Any]:
    return {
        "risk_level": "Low",
        "readmission_probability": 0.0,
        "risk_factors": ["Baseline readmission risk"],
    }


def _normalize_duplicate_alerts(alerts: Optional[list]) -> list[dict]:
    """Normalize duplicate alert payload to frontend-compatible shape."""
    normalized_alerts: list[dict] = []
    for alert in alerts or []:
        if not isinstance(alert, dict):
            continue

        therapeutic_class = (
            alert.get("therapeutic_class")
            or alert.get("drug_class")
            or "UNKNOWN"
        )
        drugs = alert.get("drugs") or alert.get("duplicate_drugs") or []
        risk = alert.get("risk") or "Moderate"
        reason = alert.get("reason") or alert.get("issue") or "Duplicate medication detected"

        normalized_alerts.append(
            {
                "therapeutic_class": str(therapeutic_class),
                "drugs": [str(drug) for drug in drugs],
                "risk": str(risk),
                "reason": str(reason),
            }
        )

    return normalized_alerts


def _sanitize_reconciled_medications(medications: Optional[Iterable[Any]]) -> list[str]:
    """Normalize and filter reconciled medication names for response safety."""
    normalized = set()
    for medication in medications or []:
        standardized = normalize_drug(str(medication))
        if standardized:
            normalized.add(standardized)
    return sorted(normalized)


def _check_ddi_pair_openfda(drug_a: str, drug_b: str, allow_live_lookup: bool = True) -> Optional[Dict]:
    """
    Check for drug-drug interactions using OpenFDA data only.
    Returns interaction details if both drugs have known interactions mentioning each other.
    """
    if not drug_a or not drug_b:
        return None
    
    drug_a_upper = drug_a.upper().strip()
    drug_b_upper = drug_b.upper().strip()
    
    # Get OpenFDA interaction data for both drugs
    safety_a = drug_knowledge_service.get_medication_safety_profile(
        drug_a_upper,
        allow_live_lookup=allow_live_lookup,
    )
    safety_b = drug_knowledge_service.get_medication_safety_profile(
        drug_b_upper,
        allow_live_lookup=allow_live_lookup,
    )
    
    interactions_a = safety_a.get("drug_interactions", [])
    interactions_b = safety_b.get("drug_interactions", [])
    boxed_a = safety_a.get("boxed_warning", [])
    boxed_b = safety_b.get("boxed_warning", [])
    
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
        risk = "High" if boxed_a or boxed_b else "Medium"
        return {
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": risk,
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
    
    return None


def _build_default_context_verification(reconciliation_output: Dict[str, Any]) -> Dict[str, Any]:
    changes = reconciliation_output.get("changes", {}) if isinstance(reconciliation_output, dict) else {}
    unexplained_changes = []

    for med in changes.get("stopped", []):
        unexplained_changes.append(
            {
                "medication_name": med,
                "change_type": "missing",
                "reason": "No context verification input provided",
            }
        )

    for med in changes.get("started", []):
        unexplained_changes.append(
            {
                "medication_name": med,
                "change_type": "added",
                "reason": "No context verification input provided",
            }
        )

    return {
        "intentional_changes": [],
        "unexplained_changes": unexplained_changes,
    }


def _build_event_date_map(
    prescriptions_df,
    medication_names: Iterable[str],
    date_column: str,
) -> Dict[str, str]:
    targets = {name for name in medication_names if isinstance(name, str) and name.strip()}
    if not targets or date_column not in prescriptions_df.columns:
        return {}

    latest_dates_by_med: Dict[str, pd.Timestamp] = {}

    for row in prescriptions_df.itertuples(index=False):
        raw_drug = getattr(row, "drug", None)
        if not isinstance(raw_drug, str):
            continue

        normalized_drug = normalize_drug(raw_drug)
        if not normalized_drug or normalized_drug not in targets:
            continue

        raw_event_date = getattr(row, date_column, None)
        parsed_event_date = pd.to_datetime(raw_event_date, errors="coerce")
        if pd.isna(parsed_event_date):
            continue

        previous_date = latest_dates_by_med.get(normalized_drug)
        if previous_date is None or parsed_event_date > previous_date:
            latest_dates_by_med[normalized_drug] = parsed_event_date

    return {
        medication: event_date.date().isoformat()
        for medication, event_date in latest_dates_by_med.items()
    }


def _coerce_hadm_id(value: Any) -> Optional[int]:
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except Exception:
        pass

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _backfill_cached_change_dates(cached_doc: Dict[str, Any], prescriptions_df) -> bool:
    changes = cached_doc.get("changes")
    if not isinstance(changes, dict):
        return False

    started = changes.get("started") or []
    stopped = changes.get("stopped") or []
    if not isinstance(started, list):
        started = []
    if not isinstance(stopped, list):
        stopped = []

    existing_started_dates = changes.get("started_dates")
    existing_stopped_dates = changes.get("stopped_dates")
    if not isinstance(existing_started_dates, dict):
        existing_started_dates = {}
    if not isinstance(existing_stopped_dates, dict):
        existing_stopped_dates = {}

    current_hadm_id = _coerce_hadm_id(cached_doc.get("current_hadm_id"))
    previous_hadm_id = _coerce_hadm_id(cached_doc.get("previous_hadm_id"))

    if current_hadm_id is None:
        return False

    current_prescriptions = prescriptions_df[prescriptions_df["hadm_id"] == current_hadm_id]
    previous_prescriptions = (
        prescriptions_df[prescriptions_df["hadm_id"] == previous_hadm_id]
        if previous_hadm_id is not None else prescriptions_df.iloc[0:0]
    )

    computed_started_dates = _build_event_date_map(
        current_prescriptions,
        started,
        "starttime",
    )
    computed_stopped_dates = _build_event_date_map(
        previous_prescriptions,
        stopped,
        "stoptime",
    )

    merged_started_dates = {**computed_started_dates, **existing_started_dates}
    merged_stopped_dates = {**computed_stopped_dates, **existing_stopped_dates}

    changed = (
        merged_started_dates != existing_started_dates
        or merged_stopped_dates != existing_stopped_dates
        or "started_dates" not in changes
        or "stopped_dates" not in changes
    )

    if not changed:
        return False

    changes["started_dates"] = merged_started_dates
    changes["stopped_dates"] = merged_stopped_dates
    cached_doc["changes"] = changes
    return True


async def get_reconciliation_for_admission(
    subject_id: int,
    hadm_id: int,
    context_verification_output: Optional[Dict[str, Any]] = None,
    persist: bool = False,
):
    t_start = time.perf_counter()

    # Fast-path: return cached persisted reconciliation when available
    if persist:
        try:
            cached_doc = await reconciliation_collection.find_one(
                {
                    "subject_id": int(subject_id),
                    "current_hadm_id": int(hadm_id),
                    "type": "admission_reconciliation",
                },
                sort=[("updated_at", -1), ("created_at", -1)],
            )
            if cached_doc:
                update_fields: Dict[str, Any] = {}

                if not cached_doc.get("readmission_risk"):
                    try:
                        cached_doc["readmission_risk"] = predict_readmission_risk(subject_id, hadm_id)
                    except Exception as readmission_error:
                        logger.warning(
                            f"Readmission risk prediction failed for cached reconciliation: {readmission_error}"
                        )
                        cached_doc["readmission_risk"] = _default_readmission_risk()

                    update_fields["readmission_risk"] = cached_doc["readmission_risk"]

                try:
                    prescriptions = load_prescriptions()
                    if _backfill_cached_change_dates(cached_doc, prescriptions):
                        update_fields["changes"] = cached_doc.get("changes", {})
                except Exception as date_backfill_error:
                    logger.warning(f"Failed to backfill cached medication change dates: {date_backfill_error}")

                if update_fields:
                    update_fields["updated_at"] = datetime.utcnow()
                    try:
                        await reconciliation_collection.update_one(
                            {
                                "subject_id": int(subject_id),
                                "current_hadm_id": int(hadm_id),
                                "type": "admission_reconciliation",
                            },
                            {"$set": update_fields},
                        )
                    except Exception as update_error:
                        logger.warning(f"Failed to backfill cached reconciliation fields: {update_error}")

                cached_reconciled = cached_doc.get("reconciled_medications")
                sanitized_reconciled = _sanitize_reconciled_medications(cached_reconciled)
                if sanitized_reconciled != (cached_reconciled or []):
                    cached_doc["reconciled_medications"] = sanitized_reconciled
                    try:
                        await reconciliation_collection.update_one(
                            {
                                "subject_id": int(subject_id),
                                "current_hadm_id": int(hadm_id),
                                "type": "admission_reconciliation",
                            },
                            {
                                "$set": {
                                    "reconciled_medications": sanitized_reconciled,
                                    "updated_at": datetime.utcnow(),
                                }
                            },
                        )
                    except Exception as sanitize_update_error:
                        logger.warning(
                            f"Failed to sanitize cached reconciled medications: {sanitize_update_error}"
                        )

                cached_doc.pop("_id", None)
                cached_doc["duplicate_alerts"] = _normalize_duplicate_alerts(
                    cached_doc.get("duplicate_alerts")
                )
                logger.info(
                    f"  ⏱ Reconciliation cache hit for subject_id={subject_id}, hadm_id={hadm_id} "
                    f"({time.perf_counter()-t_start:.3f}s)"
                )
                return cached_doc
        except Exception as cache_error:
            logger.warning(f"Reconciliation cache lookup failed, continuing with fresh compute: {cache_error}")

    t0 = time.perf_counter()
    admissions = load_admissions()
    prescriptions = load_prescriptions()
    patients = load_patients()
    logger.info(f"  ⏱ CSV loading → {time.perf_counter()-t0:.3f}s")

    # 1️⃣ Validate admissions
    patient_adms = admissions[
        admissions["subject_id"] == subject_id
    ].sort_values("admittime").reset_index(drop=True)

    if patient_adms.empty:
        raise HTTPException(status_code=404, detail="No admissions found")

    if hadm_id not in patient_adms["hadm_id"].values:
        raise HTTPException(status_code=404, detail="Admission not found")

    # 2️⃣ Previous admission (use positional index, not label index)
    matching_positions = patient_adms.index[
        patient_adms["hadm_id"] == hadm_id
    ].tolist()

    if not matching_positions:
        raise HTTPException(status_code=404, detail="Admission not found")

    current_pos = matching_positions[0]

    hadm_sequence = patient_adms["hadm_id"].tolist()
    prev_hadm_id = hadm_sequence[current_pos - 1] if current_pos > 0 else None

    # 3️⃣ Load medications
    current_prescriptions = prescriptions[
        prescriptions["hadm_id"] == hadm_id
    ]
    current_raw = current_prescriptions["drug"].dropna().tolist()

    previous_prescriptions = (
        prescriptions[
            prescriptions["hadm_id"] == prev_hadm_id
        ]
        if prev_hadm_id is not None else prescriptions.iloc[0:0]
    )
    previous_raw = (
        previous_prescriptions["drug"].dropna().tolist()
        if prev_hadm_id is not None else []
    )

    # 4️⃣ Normalize to ingredient level (use drug names directly, skip API calls)
    current_meds = [m.upper().strip() for m in current_raw]
    previous_meds = [m.upper().strip() for m in previous_raw]

    # 5️⃣ Reconciliation
    t0 = time.perf_counter()
    reconciliation = reconcile_medications(
        current_meds=current_meds,
        previous_meds=previous_meds
    )

    started_dates = _build_event_date_map(
        current_prescriptions,
        reconciliation.get("started", []),
        "starttime",
    )
    stopped_dates = _build_event_date_map(
        previous_prescriptions,
        reconciliation.get("stopped", []),
        "stoptime",
    )

    cleaned_meds = reconciliation["cleaned_medications"]
    cleaned_meds = _sanitize_reconciled_medications(cleaned_meds)
    logger.info(f"  ⏱ Reconciliation → {time.perf_counter()-t0:.3f}s")

    # 6️⃣ Duplicate detection
    therapeutic_dup_alerts = detect_therapeutic_duplications(cleaned_meds)
    simple_dup_alerts = detect_duplicate_therapy(current_meds)
    simple_dup_alerts = _normalize_duplicate_alerts(simple_dup_alerts)

    # 7️⃣ Pair-level DDI (with error handling for API failures)
    t0 = time.perf_counter()
    pair_ddi_alerts = []
    ddi_data_available = True

    # Warm OpenFDA cache in background to keep request latency low.
    # DDI checks below stay cache-only to avoid long live lookups in user-facing requests.
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(drug_knowledge_service.batch_prefetch_async(cleaned_meds))
    except Exception as prefetch_error:
        logger.warning(f"OpenFDA background prefetch could not be scheduled: {prefetch_error}")

    for drug_a, drug_b in combinations(cleaned_meds, 2):
        try:
            # Avoid live synchronous OpenFDA calls in the request path.
            # Profiles are prefetched asynchronously above.
            result = _check_ddi_pair_openfda(drug_a, drug_b, allow_live_lookup=False)
            if result:
                pair_ddi_alerts.append(result)
                
                # 🔹 Persist DDI alert to new collection for workflow v2
                if persist:
                    try:
                        await ddi_alert_service.create_ddi_alert(
                            subject_id=subject_id,
                            hadm_id=hadm_id,
                            drug_a=drug_a,
                            drug_b=drug_b,
                            severity=result.get("risk", "Medium"),
                            source=result.get("source", "OpenFDA"),
                            evidence=result.get("evidence")
                        )
                    except Exception as ddi_persist_error:
                        logger.error(f"⚠️ Failed to persist DDI alert: {ddi_persist_error}")
                        # Don't fail the entire reconciliation if persistence fails
                    
                    await audit_service.log_event(
                        subject_id=subject_id,
                        hadm_id=hadm_id,
                        event_type="DDI_ALERT",
                        event_data={
                            "drug_a": drug_a,
                            "drug_b": drug_b,
                            "risk": result["risk"]
                        }
                    )
        except Exception as e:
            logger.error(
                f"❌ DDI check failed for {drug_a}/{drug_b}: {e}. "
                f"Continuing with other pairs."
            )
            ddi_data_available = False
            # Continue processing other pairs even if one fails
            continue

    logger.info(f"  ⏱ DDI detection ({len(pair_ddi_alerts)} alerts) → {time.perf_counter()-t0:.3f}s")

    # 8️⃣ Risk scoring
    t0 = time.perf_counter()
    age_row = patients.loc[
        patients["subject_id"] == subject_id
    ]

    if age_row.empty:
        raise HTTPException(status_code=404, detail="Patient age not found")

    age = int(age_row["anchor_age"].values[0])

    risk_result = compute_risk_score(
        age=age,
        medications=cleaned_meds,
        duplicate_count=len(therapeutic_dup_alerts) + len(simple_dup_alerts),
        allow_live_lookup=False,
    )

    ddi_alert_count = len(pair_ddi_alerts)
    if risk_result.get("factors") is not None:
        updated_factors = []
        replaced = False
        for factor in risk_result["factors"]:
            if isinstance(factor, str) and "drug-drug interaction" in factor.lower():
                updated_factors.append("Drug-drug interactions detected")
                replaced = True
            else:
                updated_factors.append(factor)

        if not replaced and ddi_alert_count > 0:
            updated_factors.append("Drug-drug interactions detected")

        deduped_factors = []
        seen_factors = set()
        for factor in updated_factors:
            key = factor.strip().lower() if isinstance(factor, str) else str(factor)
            if key in seen_factors:
                continue
            seen_factors.add(key)
            deduped_factors.append(factor)

        risk_result = {**risk_result, "factors": deduped_factors}

    interaction_severity = "low"
    severity_rank = {"low": 1, "medium": 2, "high": 3}
    for ddi_alert in pair_ddi_alerts:
        ddi_level = str(ddi_alert.get("risk", "low")).strip().lower()
        if severity_rank.get(ddi_level, 0) > severity_rank.get(interaction_severity, 0):
            interaction_severity = ddi_level

    logger.info(f"  ⏱ Risk scoring (score={risk_result.get('score', 0)}) → {time.perf_counter()-t0:.3f}s")

    discrepancies = {
        "changes": {
            "stopped": reconciliation.get("stopped", []),
            "started": reconciliation.get("started", []),
            "continued": reconciliation.get("continued", []),
        }
    }
    context_verification = context_verification_output or _build_default_context_verification(discrepancies)

    risk_prioritization = run_risk_prioritization_engine(
        discrepancies=discrepancies,
        interaction_severity=interaction_severity,
        context_verification_output=context_verification,
    )

    readmission_risk = None
    try:
        readmission_risk = predict_readmission_risk(subject_id, hadm_id)
    except Exception as readmission_error:
        logger.warning(f"Readmission risk prediction failed: {readmission_error}")
        readmission_risk = _default_readmission_risk()

    risk_audit_meta = {
        "dedupe_key": None,
        "suppressed": False,
        "suppression_reason": None,
        "throttle_minutes": 60,
    }

    if persist:
        controlled_risk_prioritization, risk_audit_meta = await apply_alert_controls(
            alerts_collection=interaction_alerts_collection,
            subject_id=subject_id,
            hadm_id=hadm_id,
            risk_alert=risk_prioritization,
            throttle_minutes=60,
        )

        risk_alert_document = {
            "type": "risk_prioritization_alert",
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "alert": controlled_risk_prioritization,
            "dedupe_key": risk_audit_meta["dedupe_key"],
            "suppressed": risk_audit_meta["suppressed"],
            "suppression_reason": risk_audit_meta["suppression_reason"],
            "throttle_minutes": risk_audit_meta["throttle_minutes"],
            "created_at": datetime.utcnow(),
        }
        await interaction_alerts_collection.insert_one(risk_alert_document)

        await audit_service.log_event(
            subject_id=subject_id,
            hadm_id=hadm_id,
            event_type=("RISK_ALERT_SUPPRESSED" if risk_audit_meta["suppressed"] else "RISK_ALERT_EMITTED"),
            event_data={
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "event_type": ("RISK_ALERT_SUPPRESSED" if risk_audit_meta["suppressed"] else "RISK_ALERT_EMITTED"),
                "alert_level": controlled_risk_prioritization["alert_level"],
                "message": controlled_risk_prioritization["message"],
                "recommended_action": controlled_risk_prioritization["recommended_action"],
                "dedupe_key": risk_audit_meta["dedupe_key"],
                "suppressed": risk_audit_meta["suppressed"],
                "suppression_reason": risk_audit_meta["suppression_reason"],
                "throttle_minutes": risk_audit_meta["throttle_minutes"],
            },
        )
    else:
        controlled_risk_prioritization = risk_prioritization

    # 9️⃣ Final response
    response_data = {
        "type": "admission_reconciliation",
        "subject_id": int(subject_id),
        "hadm_id": int(hadm_id),
        "current_hadm_id": int(hadm_id),
        "previous_hadm_id": int(prev_hadm_id) if prev_hadm_id is not None else None,
        "changes": {
            "stopped": reconciliation["stopped"],
            "started": reconciliation["started"],
            "continued": reconciliation["continued"],
            "started_dates": started_dates,
            "stopped_dates": stopped_dates,
        },
        "reconciled_medications": cleaned_meds,
        "ddi_alerts": pair_ddi_alerts,
        "ddi_data_available": ddi_data_available,
        "duplicate_alerts": simple_dup_alerts,
        "therapeutic_duplication_alerts": therapeutic_dup_alerts,
        "risk": risk_result,
        "risk_prioritization": controlled_risk_prioritization,
        "readmission_risk": readmission_risk,
        "updated_at": datetime.utcnow(),
    }
    
    if persist:
        await audit_service.log_event(
            subject_id=subject_id,
            hadm_id=hadm_id,
            event_type="RECONCILIATION_GENERATED",
            event_data={
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "action": "RECONCILIATION_GENERATED"
            }
        )

    # 🔹 Save reconciliation result
    if persist:
        if hasattr(reconciliation_collection, "update_one"):
            await reconciliation_collection.update_one(
                {
                    "subject_id": int(subject_id),
                    "current_hadm_id": int(hadm_id),
                    "type": "admission_reconciliation",
                },
                {
                    "$set": response_data,
                    "$setOnInsert": {"created_at": datetime.utcnow()},
                },
                upsert=True,
            )
        else:
            fallback_document = {**response_data, "created_at": datetime.utcnow()}
            await reconciliation_collection.insert_one(fallback_document)

        # 🔹 Audit log
        await audit_collection.insert_one({
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "action": "RECONCILIATION_GENERATED",
            "timestamp": datetime.utcnow()
        })

    logger.info(f"  ⏱ Total reconciliation pipeline → {time.perf_counter()-t_start:.3f}s")
    return response_data
