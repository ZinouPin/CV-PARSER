"""SQLite storage for candidate applications."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from config import DATA_DIR, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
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
)
"""


def init_db() -> None:
    """Create the applications table if it does not exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute(SCHEMA)
        con.commit()


@contextmanager
def get_conn():
    """Yield a connection with row access by column name, committing on success."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
