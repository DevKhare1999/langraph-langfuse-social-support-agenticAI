from app.db import get_db_connection

def create_product(name: str, price: float, description: str) -> None:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO products (name, price, description) VALUES (%s, %s, %s)",
                (name, price, description)
            )
    finally:
        conn.close()
