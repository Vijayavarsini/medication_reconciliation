from fastapi import APIRouter, Depends
from backend.app.auth.dependencies import require_role
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("/")
def get_audit_logs(
    user=Depends(require_role(["admin"]))
):
    return audit_service.get_events()

@router.post("/override")
def override_ddi(
    subject_id: int,
    hadm_id: int,
    drug_a: str,
    drug_b: str,
    clinician_id: str,
    user=Depends(require_role(["doctor", "pharmacist", "admin"]))
):
    audit_service.log_event(
        subject_id=subject_id,
        hadm_id=hadm_id,
        event_type="OVERRIDDEN",
        drug_a=drug_a,
        drug_b=drug_b,
        clinician_id=clinician_id,
        action_taken="Override"
    )

    return {"status": "Override recorded"}