from fastapi import APIRouter, Depends, HTTPException
from typing import List
from app.schemas.applicant import ApplicantCreate, ApplicantOut, ApplicantListOut, ApplicantUpdate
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

@router.patch("/{applicant_id}", response_model=ApplicantOut)
def patch(applicant_id: int, payload: ApplicantUpdate, user=Depends(get_current_user)):
    # Basic server-side sanity normalizations (optional)
    if payload.age is not None and payload.age < 1:
        raise HTTPException(status_code=400, detail="age must be >= 1")
    if payload.family_size is not None and payload.family_size < 1:
        raise HTTPException(status_code=400, detail="family_size must be >= 1")
    if payload.monthly_income_aed is not None and payload.monthly_income_aed < 0:
        raise HTTPException(status_code=400, detail="monthly_income_aed must be >= 0")
    if payload.liabilities_aed is not None and payload.liabilities_aed < 0:
        raise HTTPException(status_code=400, detail="liabilities_aed must be >= 0")
    if payload.assets_aed is not None and payload.assets_aed < 0:
        raise HTTPException(status_code=400, detail="assets_aed must be >= 0")
    if payload.skills is not None:
        payload.skills = [s.strip() for s in payload.skills if s and s.strip()]

    row = svc.update_applicant(applicant_id, payload)
    if not row:
        raise HTTPException(status_code=404, detail="Applicant not found")
    return ApplicantOut(**row)
