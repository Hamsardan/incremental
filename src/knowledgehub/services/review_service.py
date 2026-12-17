import sqlite3
import uuid
import json
from datetime import datetime

from knowledgehub.config.settings import settings

DB_PATH = settings.review_db

def create_review_request(claim_id, thread_id, report):
    review_id = str(uuid.uuid4())

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                review_id TEXT PRIMARY KEY,
                claim_id TEXT,
                thread_id TEXT UNIQUE,
                report TEXT,
                status TEXT,
                created_at TEXT
            )
        """)

        existing = conn.execute(
            "SELECT review_id FROM reviews WHERE thread_id = ?",
            (thread_id,)
        ).fetchone()

        if existing:
            return existing[0]

        conn.execute(
            "INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?)",
            (
                review_id,
                claim_id,
                thread_id,
                json.dumps(report),
                "pending_review",
                datetime.now().isoformat()
            )
        )

    return review_id

def save_decision(review_id, reviewer_id, decision, reason):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS review_decisions (
                review_id TEXT PRIMARY KEY,
                reviewer_id TEXT,
                decision TEXT,
                reason TEXT,
                timestamp TEXT
            )
        """)

        conn.execute(
            "INSERT INTO review_decisions VALUES (?, ?, ?, ?, ?)",
            (
                review_id,
                reviewer_id,
                decision,
                reason,
                datetime.now().isoformat()
            )
        )

        conn.execute(
            "UPDATE reviews SET status = ? WHERE review_id = ?",
            (decision, review_id)
        )

def get_review(review_id):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT * FROM reviews WHERE review_id = ?",
            (review_id,)
        ).fetchone()

    return row

def list_pending_reviews():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("""
            SELECT review_id, claim_id, thread_id, created_at
            FROM reviews
            WHERE status = 'pending_review'
            ORDER BY created_at DESC
        """).fetchall()

    return [
        {
            "review_id": row[0],
            "claim_id": row[1],
            "thread_id": row[2],
            "created_at": row[3]
        }
        for row in rows
    ]

def save_audit(claim_id, review_id, reviewer_id, decision, reason, old_status, new_status):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id TEXT,
                review_id TEXT,
                reviewer_id TEXT,
                decision TEXT,
                reason TEXT,
                old_status TEXT,
                new_status TEXT,
                timestamp TEXT
            )
        """)

        conn.execute(
            """INSERT INTO audit
               (claim_id, review_id, reviewer_id, decision, reason,
                old_status, new_status, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                claim_id, review_id, reviewer_id, decision, reason,
                old_status, new_status, datetime.now().isoformat()
            )
        )


def get_audit(claim_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id TEXT,
                review_id TEXT,
                reviewer_id TEXT,
                decision TEXT,
                reason TEXT,
                old_status TEXT,
                new_status TEXT,
                timestamp TEXT
            )
        """)

        rows = conn.execute(
            "SELECT * FROM audit WHERE claim_id = ? ORDER BY id",
            (claim_id,)
        ).fetchall()

    return rows