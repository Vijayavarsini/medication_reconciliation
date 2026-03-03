from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field


RoleLiteral = Literal["admin", "doctor", "pharmacist"]
StatusLiteral = Literal["active", "disabled"]


class AdminAuditEntry(BaseModel):
    subject_id: int
    hadm_id: int
    event_type: str
    timestamp: datetime
    clinician_id: Optional[str] = None
    action_taken: Optional[str] = None
    drug_a: Optional[str] = None
    drug_b: Optional[str] = None
    risk: Optional[str] = None


class OpenFDAStatus(BaseModel):
    status: Literal["up", "down"]
    latency_ms: Optional[int] = None
    checked_at: datetime


class AdminOverviewResponse(BaseModel):
    total_users: int
    doctors: int
    pharmacists: int
    admins: int
    patients: int
    total_alerts: int
    overridden_alerts: int
    high_severity_alerts: int
    openfda_status: OpenFDAStatus
    recent_activity: List[AdminAuditEntry]


class UserSummary(BaseModel):
    username: str
    role: RoleLiteral
    status: StatusLiteral
    created_at: datetime


class UserListResponse(BaseModel):
    items: List[UserSummary]
    page: int
    page_size: int
    total: int
    total_pages: int


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    role: RoleLiteral
    status: StatusLiteral = "active"


class UserUpdateRequest(BaseModel):
    role: Optional[RoleLiteral] = None


class UserStatusUpdateRequest(BaseModel):
    status: StatusLiteral
