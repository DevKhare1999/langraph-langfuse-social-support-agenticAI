from typing import Optional, List, Dict, Any, Tuple
from app.db import get_db_connection
from app.schemas.applicant import ApplicantCreate, ApplicantUpdate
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

def update_applicant(applicant_id: int, payload: ApplicantUpdate) -> Optional[Dict[str, Any]]:
    """
    Partially updates an applicant. If extra_data is provided:
      - merge (default): applicants.extra_data = applicants.extra_data || <payload.extra_data>
      - replace: applicants.extra_data = <payload.extra_data>
    Returns the updated row (or None if not found).
    """
    # Build dynamic SQL
    fields_map: Dict[str, Any] = {}
    set_clauses: List[str] = []
    args: List[Any] = []

    def add_field(col: str, val: Any):
        set_clauses.append(f"{col} = %s")
        args.append(val)

    # Basic scalar/array fields
    for col in [
        ("name", payload.name),
        ("emirates_id", payload.emirates_id),
        ("age", payload.age),
        ("family_size", payload.family_size),
        ("job_role", payload.job_role),
        ("skills", payload.skills),
        ("monthly_income_aed", payload.monthly_income_aed),
        ("liabilities_aed", payload.liabilities_aed),
        ("assets_aed", payload.assets_aed),
        ("employment_history_months", payload.employment_history_months),
        ("region", payload.region),
    ]:
        c, v = col
        if v is not None:
            add_field(c, v)

    # extra_data strategy
    if payload.extra_data is not None:
        if payload.extra_strategy == "replace":
            set_clauses.append("extra_data = %s")
            args.append(json.dumps(payload.extra_data))
        else:  # merge
            set_clauses.append("extra_data = COALESCE(extra_data, '{}'::jsonb) || %s::jsonb")
            args.append(json.dumps(payload.extra_data))

    if not set_clauses:
        # nothing to update
        return get_applicant(applicant_id)

    set_sql = ", ".join(set_clauses)
    args.append(applicant_id)

    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(f"""
                UPDATE applicants
                SET {set_sql}
                WHERE id = %s
                RETURNING *;
            """, args)
            row = cur.fetchone()
            return row
    finally:
        conn.close()
