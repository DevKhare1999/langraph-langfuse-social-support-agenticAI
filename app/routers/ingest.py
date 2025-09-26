from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from typing import Optional
from app.routers.deps import get_current_user
from app.schemas.applicant import ApplicantOut, ApplicantUpdate, ApplicantCreate
from app.services import applicant_service
from app.services import document_service as ds
from app.services import document_store_service as store

router = APIRouter(prefix="/ingest", tags=["ingest"])

@router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    save: bool = Query(default=False, description="If true, create a new applicant from extracted data"),
    applicant_id: Optional[int] = Query(default=None, description="If provided, link this doc and UPDATE that applicant using mapped data"),
    user=Depends(get_current_user),
):
    """
    Upload a PDF/Image; extract raw text via pdfplumber or OCR; map to Applicant fields via LLM.
    - If applicant_id is given: link doc and PATCH that applicant with mapped fields (merge extra_data).
    - Else if save=true: create a NEW applicant from mapped fields and link doc.
    - Else: just return the mapped fields (no DB changes except saving the document row).
    """
    # 1) Read & persist file
    try:
        content = file.file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read upload: {e}")
    
    # Save to storage
    stored_path = ds.save_uploaded_file(file.filename, file.content_type, content)

    # 2) Extract raw text (pdfplumber -> OCR fallback)
    if ds._is_pdf(file.filename, file.content_type):
        raw_text, ocr_used = ds.extract_text_from_pdf_bytes(content)
    else:
        raw_text, ocr_used = ds.extract_text_from_image_bytes(content)

    # 3) Create document row (unlinked for now)
    doc_id = store.insert_document(
        applicant_id=None,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        stored_path=stored_path,
        ocr_used=ocr_used,
        text_chars=len(raw_text or ""),
        extracted_text=raw_text or "",
    )

    # 4) Map text -> Applicant fields via LLM
    try:
        mapped = ds.map_text_to_applicant_fields(raw_text or "")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM mapping failed: {e}")

    # --- Normalize minimal types ---
    # ensure skills list
    if isinstance(mapped.get("skills"), str):
        mapped["skills"] = [s.strip() for s in mapped["skills"].split(",") if s.strip()]
    mapped.setdefault("extra_data", {})

    # 5A) If applicant_id provided -> UPDATE existing (partial update)
    updated_applicant_id = None
    if applicant_id:
        row = applicant_service.get_applicant(applicant_id)
        if not row:
            raise HTTPException(status_code=404, detail="Applicant to link not found")

        # Build ApplicantUpdate from mapped; merge extra_data by default
        update_payload = ApplicantUpdate(
            name=mapped.get("name"),
            emirates_id=mapped.get("emirates_id"),
            age=mapped.get("age"),
            family_size=mapped.get("family_size"),
            job_role=mapped.get("job_role"),
            skills=mapped.get("skills"),
            monthly_income_aed=mapped.get("monthly_income_aed"),
            liabilities_aed=mapped.get("liabilities_aed"),
            assets_aed=mapped.get("assets_aed"),
            employment_history_months=mapped.get("employment_history_months"),
            region=mapped.get("region"),
            extra_data=mapped.get("extra_data"),
            extra_strategy="merge",  # <— merge extra_data into existing JSONB
        )

        updated = applicant_service.update_applicant(applicant_id, update_payload)
        if not updated:
            raise HTTPException(status_code=500, detail="Failed to update applicant")
        store.link_document_to_applicant(doc_id, applicant_id)
        updated_applicant_id = applicant_id

    # 5B) Else if save=true -> CREATE new applicant
    created_applicant_id = None
    if not applicant_id and save:
        # Fill sensible defaults if LLM missed something
        defaults = {
            "name": "Unknown",
            "emirates_id": "N/A",
            "age": 18,
            "family_size": 1,
            "job_role": "Unknown",
            "skills": mapped.get("skills", []),
            "monthly_income_aed": float(mapped.get("monthly_income_aed") or 0.0),
            "liabilities_aed": float(mapped.get("liabilities_aed") or 0.0),
            "assets_aed": float(mapped.get("assets_aed") or 0.0),
            "employment_history_months": int(mapped.get("employment_history_months") or 0),
            "region": mapped.get("region") or "UAE",
            "extra_data": mapped.get("extra_data") or {},
        }
        for k, v in defaults.items():
            mapped.setdefault(k, v)

        new_id = applicant_service.create_applicant(ApplicantCreate(**mapped))
        store.link_document_to_applicant(doc_id, new_id)
        created_applicant_id = new_id

    # 6) Response
    return {
        "document_id": doc_id,
        "stored_path": stored_path,
        "ocr_used": ocr_used,
        "text_char_count": len(raw_text or ""),
        "extracted_fields": mapped,
        "updated_applicant_id": updated_applicant_id,
        "created_applicant_id": created_applicant_id,
    }
