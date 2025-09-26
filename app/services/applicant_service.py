from typing import Optional, List, Dict, Any
from app.db import get_db_connection
from app.schemas.applicant import ApplicantCreate
import json

def create_applicant(payload: ApplicantCreate) -> int:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO applicants
                (name, emirates_id, age, family_size, job_role, skills, monthly_income_aed, liabilities_aed,
                 assets_aed, employment_history_months, region, extra_data)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
            """, (
                payload.name, payload.emirates_id, payload.age, payload.family_size, payload.job_role,
                payload.skills, payload.monthly_income_aed, payload.liabilities_aed, payload.assets_aed,
                payload.employment_history_months, payload.region, json.dumps(payload.extra_data)
            ))
            return cur.fetchone()["id"]
    finally:
        conn.close()

def get_applicant(applicant_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM applicants WHERE id=%s", (applicant_id,))
            return cur.fetchone()
    finally:
        conn.close()

def list_applicants() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM applicants ORDER BY id DESC")
            return cur.fetchall()
    finally:
        conn.close()
