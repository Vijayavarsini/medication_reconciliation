from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.reconciliation import ReconciliationEngineResponse


class ClinicalChangeExplanation(BaseModel):
    medication_name: str
    change_type: Literal["missing", "added", "modified"]
    reason: str
    matched_phrase: Optional[str] = None
    evidence_sentence: Optional[str] = None


class ClinicalNoteAnalysisRequest(BaseModel):
    discharge_summary_text: str = Field(..., min_length=1)
    reconciliation_output: ReconciliationEngineResponse
    subject_id: Optional[int] = None
    hadm_id: Optional[int] = None


class ClinicalNoteAnalysisResponse(BaseModel):
    intentional_changes: List[ClinicalChangeExplanation] = Field(default_factory=list)
    unexplained_changes: List[ClinicalChangeExplanation] = Field(default_factory=list)
