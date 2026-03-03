from pydantic import BaseModel
from typing import List


class RiskScore(BaseModel):
    level: str
    score: int
    factors: List[str]


class ReadmissionRiskResponse(BaseModel):
    risk_level: str
    readmission_probability: float
    risk_factors: List[str]