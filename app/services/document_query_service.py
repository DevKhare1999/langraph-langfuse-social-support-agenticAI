# app/services/document_query_service.py
import os
from typing import List, Optional, Dict, Any
from app.db import get_db_connection

def list_documents_for_applicant(applicant_id: int) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT id, applicant_id, filename, content_type, stored_path, ocr_used,
                       text_chars, created_at
                FROM applicant_documents
                WHERE applicant_id = %s
                ORDER BY created_at DESC
            """, (applicant_id,))
            return cur.fetchall()
    finally:
        conn.close()

def get_document(doc_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT id, applicant_id, filename, content_type, stored_path, ocr_used,
                       text_chars, extracted_text, created_at
                FROM applicant_documents
                WHERE id = %s
            """, (doc_id,))
            return cur.fetchone()
    finally:
        conn.close()
