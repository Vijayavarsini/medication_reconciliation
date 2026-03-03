from typing import List, Literal, Optional

from pydantic import BaseModel, Field


AlertLevel = Literal["high", "medium", "low"]


class ContextVerificationOutput(BaseModel):
    intentional_changes: List[dict] = Field(default_factory=list)
    unexplained_changes: List[dict] = Field(default_factory=list)


class RiskPrioritizationInput(BaseModel):
    discrepancies: dict = Field(default_factory=dict)
    interaction_severity: str = "low"
    context_verification_output: ContextVerificationOutput = Field(
        default_factory=ContextVerificationOutput
    )


class RiskPrioritizationResult(BaseModel):
    alert_level: AlertLevel
    message: str
    explanation: str
    recommended_action: str


class RiskPrioritizationAuditMeta(BaseModel):
    dedupe_key: str
    suppressed: bool = False
    suppression_reason: Optional[str] = None
    throttle_minutes: int = 60