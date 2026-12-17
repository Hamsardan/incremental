import sqlite3
import uuid

from pwdlib import PasswordHash
from knowledgehub.config.settings import settings

DB_PATH = settings.users_db
password_hash = PasswordHash.recommended()

ROLES = ["claims_officer", "claims_reviewer"]


def signup(username, password, role):
    if role not in ROLES:
        return {"ok": False, "error": "Invalid role"}

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT
            )
        """)

        existing = conn.execute(
            "SELECT user_id FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if existing:
            return {"ok": False, "error": "Username already exists"}

        user_id = str(uuid.uuid4())

        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?)",
            (user_id, username, password_hash.hash(password), role)
        )

    return {"ok": True, "user_id": user_id, "role": role}


def login(username, password):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT user_id, password, role FROM users WHERE username = ?",
            (username,)
        ).fetchone()

    if not row or not password_hash.verify(password, row[1]):
        return {"ok": False, "error": "Invalid credentials"}

    return {"ok": True, "user_id": row[0], "role": row[2]}