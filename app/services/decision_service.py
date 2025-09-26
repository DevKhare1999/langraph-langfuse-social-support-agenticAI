from typing import Optional, Dict, Any
from app.db import get_db_connection

def get_decision_by_applicant(applicant_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM decisions WHERE applicant_id=%s", (applicant_id,))
            return cur.fetchone()
    finally:
        conn.close()

def upsert_decision(applicant_id: int, decision: str, score: float , issues: str, recommendations: str, rationale: str, raw_answer: str) -> None:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
            INSERT INTO decisions (applicant_id, decision, score, issues, recommendations, rationale, raw_answer)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (applicant_id)
            DO UPDATE SET decision=EXCLUDED.decision, score=EXCLUDED.score, issues=EXCLUDED.issues,
                          recommendations=EXCLUDED.recommendations, rationale=EXCLUDED.rationale,
                          raw_answer=EXCLUDED.raw_answer, updated_at=NOW()
            """, (applicant_id, decision, score, issues, recommendations, rationale, raw_answer))
    finally:
        conn.close()
