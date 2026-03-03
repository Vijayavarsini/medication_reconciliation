from pydantic import BaseModel, Field
from typing import Dict, List, Optional
from backend.app.schemas.risk_prioritization import RiskPrioritizationResult
from backend.app.schemas.risk import ReadmissionRiskResponse


class DDIAlert(BaseModel):
    drug_a: str
    drug_b: str
    risk: str
    source: str
    evidence: Optional[str] = None


class RiskScore(BaseModel):
    level: str
    score: int
    factors: List[str]


class MedicationChanges(BaseModel):
    stopped: List[str]
    started: List[str]
    continued: List[str]
    started_dates: Dict[str, str] = Field(default_factory=dict)
    stopped_dates: Dict[str, str] = Field(default_factory=dict)


class FlaggedDrug(BaseModel):
    """Medication flagged due to an accepted DDI alert"""
    drug_name: str
    interacting_drug: str
    reason: str


class DuplicateTherapyAlert(BaseModel):
    therapeutic_class: str
    drugs: List[str]
    risk: str
    reason: str


class DuplicateMedicationAlert(BaseModel):
    therapeutic_class: str
    drugs: List[str]
    risk: str
    reason: str

class ReconciliationResponse(BaseModel):
    subject_id: int
    current_hadm_id: int
    previous_hadm_id: Optional[int]
    changes: MedicationChanges
    reconciled_medications: List[str]
    ddi_alerts: List[DDIAlert]
    duplicate_alerts: List[DuplicateMedicationAlert] = Field(default_factory=list)
    therapeutic_duplication_alerts: List[DuplicateTherapyAlert] = Field(default_factory=list)
    risk: RiskScore
    risk_prioritization: Optional[RiskPrioritizationResult] = None
    readmission_risk: Optional[ReadmissionRiskResponse] = None
    flagged_drugs: List[FlaggedDrug] = Field(
        default_factory=list,
        description="Medications flagged due to accepted DDI alerts (marked with *)"
    )


class MedicationItem(BaseModel):
    name: str = Field(..., min_length=1)
    dose: str = Field(default="")
    frequency: str = Field(default="")
    is_chronic: bool = False


class ModifiedMedication(BaseModel):
    name: str
    pre_dose: str
    post_dose: str
    pre_frequency: str
    post_frequency: str


class ReconciliationEngineRequest(BaseModel):
    pre_transition: List[MedicationItem] = Field(default_factory=list)
    post_transition: List[MedicationItem] = Field(default_factory=list)
    subject_id: Optional[int] = None
    hadm_id: Optional[int] = None


class ReconciliationEngineResponse(BaseModel):
    missing: List[MedicationItem] = Field(default_factory=list)
    added: List[MedicationItem] = Field(default_factory=list)
    modified: List[ModifiedMedication] = Field(default_factory=list)
    unchanged: List[MedicationItem] = Field(default_factory=list)
