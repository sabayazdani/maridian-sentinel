"""Database connection helpers for FGF Sentinel.

Usage:
    db = get_db()
    row = db.execute("SELECT * FROM batches WHERE batch_id=?", (bid,)).fetchone()
    close_db(db)

Call init_db() once at app startup to ensure tables exist.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Generator
from contextlib import contextmanager

# Resolve path relative to repo root regardless of working directory
_HERE = os.path.dirname(__file__)
DB_PATH = os.path.normpath(os.path.join(_HERE, "..", "..", "data", "sentinel.db"))


def get_db() -> sqlite3.Connection:
    """Open a connection with row_factory set so columns are accessible by name."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")  # better concurrent read performance
    return conn


_SCHEMA_PATH = os.path.join(_HERE, "schema.sql")


def init_db() -> None:
    """Create all tables if they don't exist. Safe to call on every startup."""
    conn = get_db()
    with open(_SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def close_db(conn: sqlite3.Connection) -> None:
    """Commit and close a connection."""
    conn.commit()
    conn.close()


@contextmanager
def get_db_conn() -> Generator[sqlite3.Connection, None, None]:
    """Context manager — auto-commits and closes on exit."""
    conn = get_db()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

