from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from pydantic import BaseModel

class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "doctor"

class UserLogin(BaseModel):
    username: str
    password: str

class AuditEvent(BaseModel):
    subject_id: int
    hadm_id: int
    event_type: str  # DDI_ALERT, ACKNOWLEDGED, OVERRIDDEN
    drug_a: Optional[str] = None
    drug_b: Optional[str] = None
    risk: Optional[str] = None
    timestamp: datetime
    clinician_id: Optional[str] = None
    action_taken: Optional[str] = None
