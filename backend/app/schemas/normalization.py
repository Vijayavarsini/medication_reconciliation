from pydantic import BaseModel, Field


class DrugNormalizationRequest(BaseModel):
    raw_input: str = Field(..., min_length=1)


class DrugNormalizationResponse(BaseModel):
    standardized_name: str
    active_ingredient: str
    matched_confidence: float = Field(..., ge=0.0, le=1.0)
