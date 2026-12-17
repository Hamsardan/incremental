import sqlite3
import uuid
from knowledgehub.config.settings import settings

DB_PATH = settings.memory_db


def create_session(user_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id TEXT UNIQUE NOT NULL
            )
        """)

        row = conn.execute(
            "SELECT session_id FROM sessions WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        if row:
            return row[0]

        session_id = str(uuid.uuid4())

        conn.execute(
            "INSERT INTO sessions VALUES (?, ?)",
            (session_id, user_id)
        )

    return session_id


def check_session(user_id, session_id):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT session_id FROM sessions WHERE user_id = ? AND session_id = ?",
            (user_id, session_id)
        ).fetchone()

    return row is not None


def save_message(session_id, role, content):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                session_id TEXT,
                role TEXT,
                content TEXT
            )
        """)

        conn.execute(
            "INSERT INTO messages VALUES (?, ?, ?)",
            (session_id, role, content)
        )


def get_history(session_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                session_id TEXT,
                role TEXT,
                content TEXT
            )
        """)

        return conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY rowid",
            (session_id,)
        ).fetchall()