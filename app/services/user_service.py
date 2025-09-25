from typing import Optional
from psycopg2 import errors
from app.db import get_db_connection
from app.core.security import get_password_hash, verify_password

def create_user(username: str, password: str) -> bool:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, get_password_hash(password)))
        return True
    except errors.UniqueViolation:
        return False
    finally:
        conn.close()

def authenticate_user(username: str, password: str) -> bool:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT password FROM users WHERE username = %s", (username,))
            row = cur.fetchone()
            if not row:
                return False
            return verify_password(password, row["password"])
    finally:
        conn.close()
