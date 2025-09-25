from typing import List
from app.db import get_db_connection

def list_agents() -> list[dict]:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT agent_name, prompt, image_url FROM agents")
            return cur.fetchall()
    finally:
        conn.close()

def create_agent(agent_name: str, prompt: str, image_url: str) -> None:
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO agents (agent_name, prompt, image_url) VALUES (%s, %s, %s)",
                (agent_name, prompt, image_url)
            )
    finally:
        conn.close()
