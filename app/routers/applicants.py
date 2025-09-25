from fastapi import APIRouter, Depends, HTTPException
from typing import List
from app.schemas.applicant import ApplicantCreate, ApplicantOut, ApplicantListOut
from app.routers.deps import get_current_user
from app.services import applicant_service as svc

router = APIRouter(prefix="/applicants", tags=["applicants"])

@router.post("", response_model=ApplicantOut, status_code=201)
def create(payload: ApplicantCreate, user=Depends(get_current_user)):
    new_id = svc.create_applicant(payload)
    row = svc.get_applicant(new_id)
    return ApplicantOut(**row)

@router.get("/{applicant_id}", response_model=ApplicantOut)
def get_one(applicant_id: int, user=Depends(get_current_user)):
    row = svc.get_applicant(applicant_id)
    if not row:
        raise HTTPException(status_code=404, detail="Applicant not found")
    return ApplicantOut(**row)

@router.get("", response_model=ApplicantListOut)
def list_all(user=Depends(get_current_user)):
    rows = svc.list_applicants()
    return {"applicants": [ApplicantOut(**r) for r in rows]}
