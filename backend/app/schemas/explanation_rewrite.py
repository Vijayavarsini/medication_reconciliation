from typing import List, Literal

from pydantic import BaseModel, Field


TargetRole = Literal["patient", "pharmacist", "doctor"]


class ExplanationRewriteRequest(BaseModel):
    normalized_explanation: str = Field(..., min_length=1)
    target_role: TargetRole
    style_constraints: List[str] = Field(default_factory=list)


class ExplanationRewriteResponse(BaseModel):
    rewritten_explanation: str
    target_role: TargetRole
    applied_style_constraints: List[str] = Field(default_factory=list)
    prompt_used: str
    masked_clinical_logic_applied: bool = True
