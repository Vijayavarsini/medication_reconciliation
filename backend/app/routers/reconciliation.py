from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime, timezone

from backend.app.auth.dependencies import require_role, get_current_user
from backend.app.db.database import (
    interaction_alerts_collection,
    reconciliation_collection,
)
from backend.app.schemas.reconciliation import (
    ReconciliationEngineRequest,
    ReconciliationEngineResponse,
    ReconciliationResponse,
)
from backend.app.schemas.risk import ReadmissionRiskResponse
from backend.app.schemas.clinical_note_analysis import (
    ClinicalNoteAnalysisRequest,
    ClinicalNoteAnalysisResponse,
)
from backend.app.schemas.drug_safety import DrugSafetyRequest, DrugSafetyResponse
from backend.app.services.admission_service import (
    get_reconciliation_for_admission
)
from backend.app.services.clinical_note_analysis_service import analyze_clinical_note
from backend.app.services.drug_safety_service import run_drug_safety_detection
from backend.app.services.reconciliation_service import run_reconciliation_engine
from backend.app.services.notification_service import notification_service
from backend.app.services.readmission_risk_service import predict_readmission_risk

router = APIRouter(
    prefix="/reconciliation",
    tags=["Medication Reconciliation"]
)


@router.get(
    "/{subject_id}/{hadm_id}",
    response_model=ReconciliationResponse
)
async def reconcile(
    subject_id: int,
    hadm_id: int,
    user=Depends(require_role(["doctor", "pharmacist", "admin"]))
):
    """
    Medication reconciliation for a given admission
    
    Role-based DDI filtering:
    - PHARMACIST: See all detected DDIs with escalation status
    - DOCTOR: See only escalated DDIs (notifications sent by pharmacist)
    - ADMIN: See everything
    """
    try:
        response = await get_reconciliation_for_admission(subject_id, hadm_id, persist=True)
        
        # 🔹 Role-based DDI filtering
        user_role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
        
        if user_role == "pharmacist" or user_role == "admin":
            # Pharmacist/Admin see all DDIs (already in response)
            pass
        elif user_role == "doctor":
            # Doctor only sees escalated DDIs
            escalated_notifications = await notification_service.get_escalated_alerts_for_admission(
                subject_id, hadm_id
            )
            
            # Convert notifications back to DDI alert format for compatibility
            escalated_ddi_list = [
                {
                    "drug_a": notif.drug_a,
                    "drug_b": notif.drug_b,
                    "risk": notif.severity,
                    "source": notif.source,
                    "evidence": notif.evidence,
                    "notification_id": notif.notification_id,
                    "escalated_by": notif.escalated_by,
                    "escalation_reason": notif.escalation_reason
                }
                for notif in escalated_notifications
            ]
            
            response["ddi_alerts"] = escalated_ddi_list
        
        # 🔹 Populate flagged_drugs for all roles (accepted DDI alerts)
        accepted_ddi_drugs = await notification_service.get_accepted_ddi_drugs_for_admission(
            subject_id, hadm_id
        )
        response["flagged_drugs"] = [
            {
                "drug_name": drug["drug_name"],
                "interacting_drug": drug["interacting_drug"],
                "reason": f"{drug['severity']} interaction"
            }
            for drug in accepted_ddi_drugs
        ]
        
        return response
        
    except HTTPException:
        raise
    except IndexError:
        raise HTTPException(
            status_code=404,
            detail="Admission data not found or incomplete"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal Server Error: {str(e)}"
        )


@router.post("/engine", response_model=ReconciliationEngineResponse)
async def reconcile_engine(
    payload: ReconciliationEngineRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    try:
        def serialize_item(item):
            if hasattr(item, "model_dump"):
                return item.model_dump()
            return item.dict()

        report = run_reconciliation_engine(
            pre_transition=[serialize_item(item) for item in payload.pre_transition],
            post_transition=[serialize_item(item) for item in payload.post_transition],
        )

        log_document = {
            "type": "engine_reconciliation",
            "subject_id": payload.subject_id,
            "hadm_id": payload.hadm_id,
            "pre_transition": [serialize_item(item) for item in payload.pre_transition],
            "post_transition": [serialize_item(item) for item in payload.post_transition],
            "report": report,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await reconciliation_collection.insert_one(log_document)

        return report
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Reconciliation engine failed: {str(exc)}")


@router.get(
    "/{subject_id}/{hadm_id}/readmission-risk",
    response_model=ReadmissionRiskResponse,
)
async def get_readmission_risk(
    subject_id: int,
    hadm_id: int,
    user=Depends(require_role(["doctor", "pharmacist", "admin"]))
):
    try:
        return predict_readmission_risk(subject_id, hadm_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Readmission risk failed: {str(exc)}")


@router.post("/clinical-note-analysis", response_model=ClinicalNoteAnalysisResponse)
async def clinical_note_analysis(
    payload: ClinicalNoteAnalysisRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    try:
        if hasattr(payload.reconciliation_output, "model_dump"):
            reconciliation_output = payload.reconciliation_output.model_dump()
        else:
            reconciliation_output = payload.reconciliation_output.dict()

        analysis = analyze_clinical_note(
            discharge_summary_text=payload.discharge_summary_text,
            reconciliation_output=reconciliation_output,
        )

        log_document = {
            "type": "clinical_note_analysis",
            "subject_id": payload.subject_id,
            "hadm_id": payload.hadm_id,
            "discharge_summary_text": payload.discharge_summary_text,
            "reconciliation_output": reconciliation_output,
            "analysis": analysis,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await reconciliation_collection.insert_one(log_document)

        return analysis
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Clinical note analysis failed: {str(exc)}")


@router.post("/drug-safety", response_model=DrugSafetyResponse)
async def detect_drug_safety(
    payload: DrugSafetyRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    try:
        def serialize_item(item):
            if hasattr(item, "model_dump"):
                return item.model_dump()
            return item.dict()

        medication_payload = [serialize_item(item) for item in payload.medications]

        result = run_drug_safety_detection(
            subject_id=payload.subject_id,
            hadm_id=payload.hadm_id,
            medications=medication_payload,
        )

        await interaction_alerts_collection.insert_one(
            {
                "type": "drug_safety_interaction_detection",
                "subject_id": payload.subject_id,
                "hadm_id": payload.hadm_id,
                "medications": medication_payload,
                "result": result,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Drug safety detection failed: {str(exc)}")