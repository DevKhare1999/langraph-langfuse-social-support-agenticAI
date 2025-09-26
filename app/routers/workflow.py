from fastapi import APIRouter, Depends, HTTPException
from app.schemas.decision import RunDecisionIn, DecisionOut, SystemContext
from app.schemas.applicant import Applicant
from app.routers.deps import get_current_user
from app.services import applicant_service, decision_service
from app.services.workflow_service import run_agentic_flow
import json

router = APIRouter(prefix="/workflow", tags=["workflow"])

@router.post("/run", response_model=DecisionOut)
def run_workflow(payload: RunDecisionIn, user=Depends(get_current_user)):
    applicant = applicant_service.get_applicant(payload.applicant_id)
    if not applicant:
        raise HTTPException(status_code=404, detail="Applicant not found")

    existing = decision_service.get_decision_by_applicant(payload.applicant_id)
    if existing and not payload.force_recompute:
        return _to_out(existing)

    result = run_agentic_flow(Applicant(**applicant), payload.system_ctx)
    decision_service.upsert_decision(
        applicant_id=payload.applicant_id,
        decision=result.get("decision","soft_decline"),
        score=result.get("score"),
        issues=json.dumps(result.get("issues", [])),
        recommendations= json.dumps(result.get("recommendations", [])),
        rationale=result.get("rationale",""),
        raw_answer=result.get("raw_answer",""),
    )
    saved = decision_service.get_decision_by_applicant(payload.applicant_id)
    return _to_out(saved)

@router.get("/records/{applicant_id}", response_model=DecisionOut)
def get_records(applicant_id: int, user=Depends(get_current_user)):
    row = decision_service.get_decision_by_applicant(applicant_id)
    if not row:
        raise HTTPException(status_code=404, detail="No records for this applicant")
    return _to_out(row)

def _to_out(row: dict) -> DecisionOut:
    return DecisionOut(
        applicant_id=row["applicant_id"],
        decision=row["decision"],
        score=row["score"],
        issues=row["issues"] or "",
        recommendations=row["recommendations"] or "",
        rationale=row["rationale"] or "",
        raw_answer=row["raw_answer"] or "{ }",
    )
