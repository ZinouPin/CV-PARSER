# db.py
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parent.parent
DATA_DIR = BASE / "data"
DB_PATH = DATA_DIR / "applications.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    """Create the applications table if it does not exist."""
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_name TEXT NOT NULL,
            email TEXT NOT NULL,
            filename TEXT,
            stored_path TEXT UNIQUE,
            score INTEGER,
            auto_status TEXT,
            final_status TEXT,
            matched_json TEXT,
            reasons_json TEXT,
            notes TEXT,
            created_at TEXT
        )"""
    )
    con.commit()
    con.close()


def get_conn():
    """Context manager that yields a sqlite3.Connection with row_factory."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()
