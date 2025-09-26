from fastapi import APIRouter, Depends, HTTPException
from app.schemas.chat import ChatRequest
from app.routers.deps import get_current_user
from app.services.decision_service import get_decision_by_applicant
from app.services.applicant_service import get_applicant
from app.services.chat_service import chat_over_records

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/enablement")
def chat_enablement(payload: ChatRequest, user=Depends(get_current_user)):
    decision_row = get_decision_by_applicant(payload.applicant_id)
    applicant_row = get_applicant(payload.applicant_id)
    if not decision_row:
        raise HTTPException(status_code=400, detail="Enablement records not computed for this applicant.")
    answer = chat_over_records(applicant_row, decision_row, [h.model_dump() for h in payload.history], payload.question)
    return {"answer": answer}
