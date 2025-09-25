from typing import Optional
from psycopg2 import errors
from app.db import get_db_connection
from app.core.security import get_password_hash, verify_password

def get_user_by_username(username: str) -> Optional[dict]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT username, password FROM users WHERE username = %s", (username,))
            return cur.fetchone()
    finally:
        conn.close()

def create_user(username: str, password: str) -> bool:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            hashed = get_password_hash(password)
            cur.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, hashed)
            )
        return True
    except errors.UniqueViolation:
        return False
    finally:
        conn.close()

def authenticate_user(username: str, password: str) -> bool:
    user = get_user_by_username(username)
    if not user:
        return False
    return verify_password(password, user["password"])
