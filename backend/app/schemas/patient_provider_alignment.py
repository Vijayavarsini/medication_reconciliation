from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.risk_prioritization import RiskPrioritizationResult


AlignmentRiskLevel = Literal["high", "medium", "low"]
MismatchType = Literal["missing_intake", "extra_medication", "incorrect_dose"]


class MedicationAlignmentItem(BaseModel):
    drug_name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(default="", max_length=100)
    frequency: str = Field(default="", max_length=100)

    @field_validator("drug_name", "dosage", "frequency")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return (value or "").strip()


class AlignmentMismatch(BaseModel):
    mismatch_type: MismatchType
    drug_name: str
    provider_dosage: Optional[str] = None
    patient_reported_dosage: Optional[str] = None
    detail: str


class AlignmentSummary(BaseModel):
    missing_intake: int = 0
    extra_medication: int = 0
    incorrect_dose: int = 0
    total_mismatches: int = 0


class AlignmentDiscrepancySignals(BaseModel):
    changes: dict[str, list[str]] = Field(default_factory=dict)


class PatientProviderAlignmentRequest(BaseModel):
    subject_id: int
    hadm_id: int
    provider_medications: list[MedicationAlignmentItem] = Field(default_factory=list)
    patient_reported_medications: list[MedicationAlignmentItem] = Field(default_factory=list)
    use_stored_sources: bool = True


class PatientProviderAlignmentResult(BaseModel):
    subject_id: int
    hadm_id: int
    provider_source: str
    mismatches: list[AlignmentMismatch] = Field(default_factory=list)
    adherence_risk: AlignmentRiskLevel
    mismatch_summary: AlignmentSummary
    discrepancy_signals: AlignmentDiscrepancySignals
    risk_prioritization: Optional[RiskPrioritizationResult] = None


class PatientProviderAlignmentApiResponse(BaseModel):
    success: bool
    message: str
    data: Optional[PatientProviderAlignmentResult] = None
    meta: Optional[dict[str, Any]] = None
    errors: Optional[list[str]] = None
