from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class MedicationPayload(BaseModel):
    drug_name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=100)
    frequency: str = Field(min_length=1, max_length=100)
    source: Literal["admission", "pharmacy", "patient_reported"]
    timestamp: datetime
    patient_id: str = Field(min_length=1, max_length=64)

    @field_validator("drug_name", "dosage", "frequency", "patient_id")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned


class StandardApiResponse(BaseModel):
    success: bool
    message: str
    data: dict[str, Any] | None = None
    meta: dict[str, Any] | None = None
    errors: list[str] | None = None
