from app.db import get_db_connection

def insert_document(applicant_id, filename, content_type, stored_path, ocr_used, text_chars, extracted_text) -> int:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO applicant_documents (applicant_id, filename, content_type, stored_path, ocr_used, text_chars, extracted_text)
                VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id
            """, (applicant_id, filename, content_type, stored_path, ocr_used, text_chars, extracted_text))
            return cur.fetchone()["id"]
    finally:
        conn.close()

def link_document_to_applicant(document_id: int, applicant_id: int) -> None:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("UPDATE applicant_documents SET applicant_id=%s WHERE id=%s", (applicant_id, document_id))
    finally:
        conn.close()
