from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DrugSafetyMedication(BaseModel):
    name: str = Field(..., min_length=1)
    dose: Optional[str] = ""


class DrugSafetyRequest(BaseModel):
    subject_id: int
    hadm_id: int
    medications: List[DrugSafetyMedication] = Field(default_factory=list)


class InteractionDetail(BaseModel):
    alert_type: Literal[
        "drug_drug",
        "drug_disease",
        "age_dose",
        "system_warning",
    ]
    severity: Literal["high", "medium", "low"]
    title: str
    drugs: List[str] = Field(default_factory=list)
    condition: Optional[str] = None
    evidence: str
    source: str


class DrugSafetyResponse(BaseModel):
    severity: Literal["high", "medium", "low"]
    interaction_details: List[InteractionDetail] = Field(default_factory=list)
    recommended_action: str
