# app/routers/documents.py
import os
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from fastapi.responses import FileResponse
from typing import Optional
from app.routers.deps import get_current_user
from app.services import document_query_service as svc

UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.abspath("./uploads"))

router = APIRouter(prefix="/documents", tags=["documents"])

@router.get("")
def list_documents(
    applicant_id: int = Query(..., description="Applicant ID"),
    user=Depends(get_current_user),
):
    rows = svc.list_documents_for_applicant(applicant_id)
    return {"documents": rows}

@router.get("/{doc_id}")
def get_document(
    doc_id: int = Path(..., description="Document ID"),
    user=Depends(get_current_user),
):
    row = svc.get_document(doc_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return row

@router.get("/{doc_id}/download")
def download_document(
    doc_id: int = Path(..., description="Document ID"),
    user=Depends(get_current_user),
):
    row = svc.get_document(doc_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")

    stored_path = row.get("stored_path")
    if not stored_path or not os.path.exists(stored_path):
        raise HTTPException(status_code=404, detail="Stored file not found")

    # Path safety: ensure file resides under UPLOAD_DIR
    try:
        common = os.path.commonpath([os.path.abspath(UPLOAD_DIR), os.path.abspath(stored_path)])
        if common != os.path.abspath(UPLOAD_DIR):
            raise HTTPException(status_code=403, detail="Access denied")
    except Exception:
        raise HTTPException(status_code=403, detail="Access denied")

    filename = row.get("filename") or os.path.basename(stored_path)
    return FileResponse(
        path=stored_path,
        media_type=row.get("content_type") or "application/octet-stream",
        filename=filename,
    )
