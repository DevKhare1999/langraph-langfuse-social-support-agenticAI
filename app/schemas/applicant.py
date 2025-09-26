from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ApplicantCreate(BaseModel):
    name: str
    emirates_id: str
    age: int
    family_size: int
    job_role: str
    skills: List[str] = Field(default_factory=list)
    monthly_income_aed: float
    liabilities_aed: float = 0.0
    assets_aed: float = 0.0
    employment_history_months: int = 0
    region: str = "UAE"
    extra_data: Dict[str, Any] = Field(default_factory=dict)   # <— NEW

class ApplicantOut(ApplicantCreate):
    id: int

class ApplicantListOut(BaseModel):
    applicants: list[ApplicantOut]
