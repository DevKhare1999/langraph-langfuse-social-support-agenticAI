from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from typing import Optional
from app.routers.deps import get_current_user
from app.schemas.applicant import ApplicantOut
from app.schemas.applicant import ApplicantCreate
from app.services import applicant_service
from app.services import document_service as ds
from app.services import document_store_service as store

router = APIRouter(prefix="/ingest", tags=["ingest"])

@router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    save: bool = Query(default=False, description="If true, create an applicant from extracted data"),
    applicant_id: Optional[int] = Query(default=None, description="If provided, link this doc to applicant"),
    user=Depends(get_current_user),
):
    """
    Upload a PDF/Image; extract raw text via pdfplumber or OCR; map to Applicant fields via LLM.
    Returns the mapped fields. If save=true, creates an Applicant row and links the document.
    If applicant_id provided, links the document to the existing applicant.
    """
    try:
        content = file.file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read upload: {e}")

    # Save to storage
    stored_path = ds.save_uploaded_file(file.filename, file.content_type, content)

    # Extract raw text
    if ds._is_pdf(file.filename, file.content_type):
        raw_text, ocr_used = ds.extract_text_from_pdf_bytes(content)
    else:
        raw_text, ocr_used = ds.extract_text_from_image_bytes(content)

    # Persist document first (without applicant link)
    doc_id = store.insert_document(
        applicant_id=None,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        stored_path=stored_path,
        ocr_used=ocr_used,
        text_chars=len(raw_text or ""),
        extracted_text=raw_text or "",
    )

    # Map text -> applicant fields (LLM)
    try:
        mapped = ds.map_text_to_applicant_fields(raw_text or "")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM mapping failed: {e}")

    # Optionally create Applicant
    new_applicant_id = None
    if save:
        try:
            # fill defaults if missing
            required = ["name","emirates_id","age","family_size","job_role","skills",
                        "monthly_income_aed","liabilities_aed","assets_aed","employment_history_months","region","extra_data"]
            for k in required:
                mapped.setdefault(k, [] if k=="skills" else ({} if k=="extra_data" else None))
            new_applicant_id = applicant_service.create_applicant(
                # Pydantic model accepts the dict, but service expects ApplicantCreate model fields
                type("X",(object,),mapped)()  # quick adapter—or construct ApplicantCreate(**mapped)
            )
            store.link_document_to_applicant(doc_id, new_applicant_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to save applicant: {e}")

    # Optionally link to existing applicant
    if applicant_id and not new_applicant_id:
        try:
            row = applicant_service.get_applicant(applicant_id)
            if not row:
                raise HTTPException(status_code=404, detail="Applicant to link not found")
            store.link_document_to_applicant(doc_id, applicant_id)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed linking document: {e}")

    return {
        "document_id": doc_id,
        "stored_path": stored_path,
        "ocr_used": ocr_used,
        "text_char_count": len(raw_text or ""),
        "extracted_fields": mapped,
        "saved_applicant_id": new_applicant_id,
    }
