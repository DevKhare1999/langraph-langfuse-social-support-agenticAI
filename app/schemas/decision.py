from pydantic import BaseModel
from typing import Any, List, Optional

class SystemContext(BaseModel):
    median_income_aed: float = 8000.0
    poverty_line_aed: float = 4500.0
    min_employment_months_required: int = 3
    high_liability_ratio_threshold: float = 0.6
    asset_cap_aed: float = 150000.0
    shortage_roles: List[str] = ["care worker","hvac technician","data analyst","nurse","electrician"]
    enablement_providers: List[str] = ["Nafis","Dubai Careers","Abu Dhabi HR","Coursera","Udacity","local job fairs"]

class RunDecisionIn(BaseModel):
    applicant_id: int
    force_recompute: bool = False
    system_ctx: SystemContext = SystemContext()

class DecisionOut(BaseModel):
    applicant_id: int 
    decision: str
    score: float | None
    issues: list[str]
    recommendations: list[Any]
    rationale: str
    raw_answer: str
