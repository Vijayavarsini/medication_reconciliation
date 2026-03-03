from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class AlertOverrideRequest(BaseModel):
    subject_id: int
    hadm_id: int
    drug_a: str
    drug_b: str
    override_reason: str
    action_taken: str

class AlertOverrideResponse(BaseModel):
    message: str
    timestamp: datetime