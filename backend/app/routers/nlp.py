from fastapi import APIRouter, HTTPException, Depends

from backend.app.auth.dependencies import require_role
from backend.app.schemas.explanation_rewrite import (
    ExplanationRewriteRequest,
    ExplanationRewriteResponse,
)
from backend.app.services.explanation_rewrite_service import generate_rewritten_explanation


router = APIRouter(prefix="/nlp", tags=["NLP"])


@router.post("/explanation-rewrite", response_model=ExplanationRewriteResponse)
def rewrite_explanation(
    payload: ExplanationRewriteRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    try:
        result = generate_rewritten_explanation(
            normalized_explanation=payload.normalized_explanation,
            target_role=payload.target_role,
            style_constraints=payload.style_constraints,
        )
        return ExplanationRewriteResponse(**result)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Explanation rewrite failed: {str(exc)}")
