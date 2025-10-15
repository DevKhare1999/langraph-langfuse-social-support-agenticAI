import threading

import psycopg2
from psycopg2.extensions import connection as PgConnection
from psycopg2.extras import RealDictCursor

from app.core.config import get_settings


_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS users (
      id SERIAL PRIMARY KEY,
      username TEXT UNIQUE NOT NULL,
      password TEXT NOT NULL,
      created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS applicants (
      id SERIAL PRIMARY KEY,
      name TEXT NOT NULL,
      emirates_id TEXT NOT NULL,
      age INT NOT NULL,
      family_size INT NOT NULL,
      job_role TEXT NOT NULL,
      skills TEXT[] NOT NULL,
      monthly_income_aed NUMERIC NOT NULL,
      liabilities_aed NUMERIC NOT NULL DEFAULT 0,
      assets_aed NUMERIC NOT NULL DEFAULT 0,
      employment_history_months INT NOT NULL DEFAULT 0,
      region TEXT NOT NULL DEFAULT 'UAE',
      created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
    """
    ALTER TABLE applicants
      ADD COLUMN IF NOT EXISTS extra_data JSONB NOT NULL DEFAULT '{}'::jsonb;
    """,
    """
    CREATE TABLE IF NOT EXISTS decisions (
      applicant_id INT PRIMARY KEY REFERENCES applicants(id) ON DELETE CASCADE,
      decision TEXT NOT NULL,
      score NUMERIC,
      issues JSONB NOT NULL DEFAULT '[]',
      recommendations JSONB NOT NULL DEFAULT '[]',
      rationale TEXT NOT NULL DEFAULT '',
      raw_answer TEXT NOT NULL DEFAULT '',
      created_at TIMESTAMPTZ DEFAULT NOW(),
      updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS applicant_documents (
      id SERIAL PRIMARY KEY,
      applicant_id INT NULL REFERENCES applicants(id) ON DELETE SET NULL,
      filename TEXT NOT NULL,
      content_type TEXT NOT NULL,
      stored_path TEXT NOT NULL,
      ocr_used BOOLEAN NOT NULL DEFAULT FALSE,
      text_chars INT NOT NULL DEFAULT 0,
      extracted_text TEXT NOT NULL DEFAULT '',
      created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """,
)

_schema_lock = threading.Lock()
_schema_initialized = False


def _ensure_schema(conn: PgConnection) -> None:
    global _schema_initialized
    if _schema_initialized:
        return

    with _schema_lock:
        if _schema_initialized:
            return
        try:
            with conn.cursor() as cur:
                for statement in _SCHEMA_STATEMENTS:
                    cur.execute(statement)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        else:
            _schema_initialized = True


def get_db_connection():
    s = get_settings()
    conn = psycopg2.connect(
        dbname=s.DB_NAME,
        user=s.DB_USER,
        password=s.DB_PASSWORD,
        host=s.DB_HOST,
        port=s.DB_PORT,
        cursor_factory=RealDictCursor,
    )

    _ensure_schema(conn)

    return conn
