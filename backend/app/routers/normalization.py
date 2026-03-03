from fastapi import APIRouter, HTTPException, Depends

from backend.app.auth.dependencies import require_role
from backend.app.schemas.normalization import (
    DrugNormalizationRequest,
    DrugNormalizationResponse,
)
from backend.app.utils.drug_normalizer import normalize_drug_name


router = APIRouter(prefix="/normalize", tags=["Normalization"])


@router.post("/drug-name", response_model=DrugNormalizationResponse)
def normalize_drug_name_endpoint(
    payload: DrugNormalizationRequest,
    user=Depends(require_role(["pharmacist", "doctor"]))
):
    try:
        result = normalize_drug_name(payload.raw_input)
        return DrugNormalizationResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Normalization failed: {str(exc)}")
