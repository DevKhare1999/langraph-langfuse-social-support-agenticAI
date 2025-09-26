from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal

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
    extra_data: Dict[str, Any] = Field(default_factory=dict)

class Applicant(BaseModel):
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
    extra_data: Dict[str, Any] = Field(default_factory=dict)

class ApplicantUpdate(BaseModel):
    # All fields optional (partial update)
    name: Optional[str] = None
    emirates_id: Optional[str] = None
    age: Optional[int] = None
    family_size: Optional[int] = None
    job_role: Optional[str] = None
    skills: Optional[List[str]] = None
    monthly_income_aed: Optional[float] = None
    liabilities_aed: Optional[float] = None
    assets_aed: Optional[float] = None
    employment_history_months: Optional[int] = None
    region: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None

    # How to handle extra_data if provided
    extra_strategy: Literal["merge", "replace"] = "merge"

class ApplicantOut(ApplicantCreate):
    id: int

class ApplicantListOut(BaseModel):
    applicants: list[ApplicantOut]
