import psycopg2
from psycopg2.extras import RealDictCursor
from app.core.config import get_settings

def get_db_connection():
    s = get_settings()
    return psycopg2.connect(
        dbname=s.DB_NAME,
        user=s.DB_USER,
        password=s.DB_PASSWORD,
        host=s.DB_HOST,
        port=s.DB_PORT,
        cursor_factory=RealDictCursor
    )
