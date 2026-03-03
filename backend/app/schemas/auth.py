from datetime import datetime
from pydantic import BaseModel, Field, model_validator


ALLOWED_ROLES = {"admin", "patient", "doctor", "pharmacist"}


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    role: str = "patient"
    subject_id: int | None = None
    hadm_id: int | None = None


class UserLogin(BaseModel):
    role: str | None = None
    username: str | None = None
    password: str | None = None
    subject_id: int | None = None
    hadm_id: int | None = None

    @model_validator(mode="after")
    def validate_credentials(self):
        if self.subject_id is not None or self.hadm_id is not None:
            if self.subject_id is None or self.hadm_id is None:
                raise ValueError("Both subject_id and hadm_id are required for patient login")
            return self

        if not self.username or not self.password:
            raise ValueError("Username and password are required for non-patient login")

        return self


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class AuthTokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str
    username: str | None = None
    subject_id: int | None = None
    hadm_id: int | None = None


class ApprovalResponse(BaseModel):
    username: str
    role: str
    approval_status: str
    approved_by: str | None = None
    approved_at: datetime | None = None


class PendingClinician(BaseModel):
    username: str
    role: str
    created_at: datetime | None = None