from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from backend.app.auth.dependencies import require_role
from backend.app.db.database import (
    interaction_alerts_collection,
    medication_admission_collection,
    medication_patient_reported_collection,
    medication_pharmacy_collection,
    patient_provider_alignment_collection,
)
from backend.app.schemas.patient_provider_alignment import (
    PatientProviderAlignmentApiResponse,
    PatientProviderAlignmentRequest,
)
from backend.app.services.patient_provider_alignment_service import (
    run_patient_provider_alignment,
    run_patient_provider_alignment_from_sources,
)
from backend.app.services.risk_prioritization_service import (
    apply_alert_controls,
    run_risk_prioritization_engine,
)

router = APIRouter(prefix="/alignment", tags=["Patient-Provider Alignment"])


def _build_risk_context(alignment_result: dict) -> dict:
    return {
        "intentional_changes": [],
        "unexplained_changes": [
            {
                "medication_name": mismatch["drug_name"],
                "change_type": mismatch["mismatch_type"],
                "reason": mismatch["detail"],
            }
            for mismatch in alignment_result.get("mismatches", [])
        ],
    }


@router.post("/patient-provider", response_model=PatientProviderAlignmentApiResponse)
async def patient_provider_alignment(
    payload: PatientProviderAlignmentRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    try:
        provider_payload = [item.model_dump() for item in payload.provider_medications]
        patient_payload = [item.model_dump() for item in payload.patient_reported_medications]

        if payload.use_stored_sources and not provider_payload and not patient_payload:
            alignment_result = await run_patient_provider_alignment_from_sources(
                subject_id=payload.subject_id,
                hadm_id=payload.hadm_id,
                medication_admission_collection=medication_admission_collection,
                medication_pharmacy_collection=medication_pharmacy_collection,
                medication_patient_reported_collection=medication_patient_reported_collection,
            )
        else:
            alignment_result = run_patient_provider_alignment(
                subject_id=payload.subject_id,
                hadm_id=payload.hadm_id,
                provider_medications=provider_payload,
                patient_reported_medications=patient_payload,
            )

        risk_prioritization = run_risk_prioritization_engine(
            discrepancies=alignment_result["discrepancy_signals"],
            interaction_severity="low",
            context_verification_output=_build_risk_context(alignment_result),
        )

        controlled_risk, risk_meta = await apply_alert_controls(
            alerts_collection=interaction_alerts_collection,
            subject_id=payload.subject_id,
            hadm_id=payload.hadm_id,
            risk_alert=risk_prioritization,
            throttle_minutes=60,
            alert_type="patient_provider_alignment_risk_alert",
        )

        alignment_result["risk_prioritization"] = controlled_risk

        await patient_provider_alignment_collection.insert_one(
            {
                "type": "patient_provider_alignment",
                "subject_id": payload.subject_id,
                "hadm_id": payload.hadm_id,
                "result": alignment_result,
                "risk_meta": risk_meta,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        await interaction_alerts_collection.insert_one(
            {
                "type": "patient_provider_alignment_risk_alert",
                "subject_id": payload.subject_id,
                "hadm_id": payload.hadm_id,
                "alert": controlled_risk,
                "dedupe_key": risk_meta["dedupe_key"],
                "suppressed": risk_meta["suppressed"],
                "suppression_reason": risk_meta["suppression_reason"],
                "throttle_minutes": risk_meta["throttle_minutes"],
                "created_at": datetime.utcnow(),
            }
        )

        return {
            "success": True,
            "message": "Patient-provider alignment completed",
            "data": alignment_result,
            "meta": {
                "provider_source": alignment_result["provider_source"],
                "alert_type": "patient_provider_alignment_risk_alert",
            },
            "errors": None,
        }
    except ValueError as exc:
        return {
            "success": False,
            "message": "Validation failed",
            "data": None,
            "meta": None,
            "errors": [str(exc)],
        }
    except Exception:
        return {
            "success": False,
            "message": "Unable to process patient-provider alignment",
            "data": None,
            "meta": None,
            "errors": ["Internal Server Error"],
        }
