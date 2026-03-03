"""
DDI Alert Schema - Models for Drug-Drug Interaction workflow v2
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum


class DDIStatus(str, Enum):
    """Status of a DDI alert in the workflow"""
    DETECTED = "detected"
    ESCALATED = "escalated"
    REVIEWED = "reviewed"
    OVERRIDDEN = "overridden"
    LEGACY = "legacy"  # Pre-v2 DDIs


class DDIAlert(BaseModel):
    """Persistent DDI Alert record"""
    alert_id: str = Field(description="Unique alert identifier")
    subject_id: int
    hadm_id: int
    drug_a: str
    drug_b: str
    severity: str = Field(description="HIGH, MEDIUM, LOW")
    source: str = Field(description="OpenFDA or other source")
    evidence: Optional[str] = Field(default=None, description="Details about the interaction")
    status: DDIStatus = Field(default=DDIStatus.DETECTED)
    detected_at: datetime
    expires_at: Optional[datetime] = Field(default=None)


class DDIAlertResponse(BaseModel):
    """Response model for DDI alerts - what pharmacist sees"""
    alert_id: str
    subject_id: int
    hadm_id: int
    drug_a: str
    drug_b: str
    severity: str
    source: str
    evidence: Optional[str]
    status: DDIStatus
    detected_at: datetime
    escalation_count: int = Field(default=0, description="How many times escalated")
    last_escalated_at: Optional[datetime] = None
    is_escalated: bool = Field(default=False)


class EscalateRequest(BaseModel):
    """Request to escalate DDI to doctor"""
    doctor_id: str = Field(description="Target doctor ID to escalate to")
    escalation_reason: Optional[str] = Field(default=None, description="Why this DDI needs doctor review (optional)")


class AcceptDDIRequest(BaseModel):
    """Request to accept escalated DDI (medication adjusted)"""
    doctor_note: Optional[str] = Field(default=None, description="Optional doctor note")


class EscalateDDIResponse(BaseModel):
    """Response when a DDI alert is escalated"""
    notification_id: str
    status: str
    message: str
    escalated_at: datetime


class DDINotification(BaseModel):
    """Pharmacist → Doctor escalation notification"""
    notification_id: str
    alert_id: str
    subject_id: int
    hadm_id: int
    escalated_by: str = Field(description="Pharmacist user ID")
    escalated_to: str = Field(description="Doctor user ID this was escalated to")
    escalated_at: datetime
    escalation_reason: Optional[str] = Field(default=None, description="Optional pharmacist escalation reason")
    viewed_by_doctor: bool = Field(default=False)
    viewed_at: Optional[datetime] = None
    action_status: str = Field(default="pending", description="pending, accepted, overridden")


class DDINotificationResponse(BaseModel):
    """Response model for notifications - what doctor sees"""
    notification_id: str
    alert_id: str
    subject_id: int
    hadm_id: int
    drug_a: str
    drug_b: str
    severity: str
    source: str
    evidence: Optional[str]
    evidence_summary: Optional[str] = None
    evidence_full: Optional[str] = None
    escalated_by: str
    escalated_to: Optional[str] = None
    escalated_at: datetime
    escalation_reason: Optional[str] = None
    action_status: str
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    overridden_at: Optional[datetime] = None
    overridden_by: Optional[str] = None
    doctor_note: Optional[str] = None
    action_taken: Optional[str] = None


class DoctorDDIResponse(BaseModel):
    """Role-filtered DDI response for doctors - only escalated"""
    ddi_alerts: List[DDINotificationResponse]
    escalated_count: int
    pending_count: int


class PharmacistDDIResponse(BaseModel):
    """Role-filtered DDI response for pharmacists - all detected + status"""
    ddi_alerts: List[DDIAlertResponse]
    detected_count: int
    escalated_count: int
    reviewed_count: int
    pending_escalation_count: int


class DDIOverrideV2(BaseModel):
    """Doctor override record (new version)"""
    override_id: str
    notification_id: str
    alert_id: str
    subject_id: int
    hadm_id: int
    drug_a: str
    drug_b: str
    override_reason: str
    action_taken: str
    clinical_justification: Optional[str] = None
    doctor_id: str
    override_at: datetime
    severity_before: str


class OverrideRequestV2(BaseModel):
    """Request to override escalated DDI"""
    notification_id: str
    override_reason: str = Field(min_length=1)
    action_taken: str = Field(min_length=1)
    clinical_justification: Optional[str] = None
