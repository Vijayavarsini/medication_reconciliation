from fastapi import APIRouter, Depends
from backend.app.auth.dependencies import require_role
from backend.app.services.patient_service import get_all_patients

router = APIRouter(prefix="/patients", tags=["Patients"])

@router.get("/")
def list_patients(
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    return get_all_patients().to_dict(orient="records")