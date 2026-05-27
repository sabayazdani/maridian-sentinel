"""Database connection helpers for FGF Sentinel.

Usage:
    db = get_db()
    row = db.execute("SELECT * FROM batches WHERE batch_id=?", (bid,)).fetchone()
    close_db(db)

Call init_db() once at app startup to ensure tables exist.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Generator
from contextlib import contextmanager

_log = logging.getLogger("sentinel.db")

_HERE = os.path.dirname(__file__)

# DB path resolution, in priority order:
#   1. SENTINEL_DB_PATH env var (explicit override; documented in .env.example)
#   2. api/data/sentinel.db — seeded DB shipped inside the API deploy. Railway
#      deploys with Root Directory = /api, so the repo-root /data dir is NOT in
#      the container. The seeded DB is committed here too so production can read it.
#   3. repo-root data/sentinel.db — local dev convenience (full repo present).
_API_DB = os.path.normpath(os.path.join(_HERE, "..", "data", "sentinel.db"))
_REPO_DB = os.path.normpath(os.path.join(_HERE, "..", "..", "data", "sentinel.db"))


def _resolve_db_path() -> str:
    env = os.getenv("SENTINEL_DB_PATH")
    if env:
        return env
    if os.path.exists(_API_DB):
        return _API_DB
    if os.path.exists(_REPO_DB):
        return _REPO_DB
    # Neither exists yet: prefer the API-local path so init_db() seeds schema
    # into a location that works under Railway's /api root.
    return _API_DB


DB_PATH = _resolve_db_path()


def get_db() -> sqlite3.Connection:
    """Open a connection with row_factory set so columns are accessible by name."""
    parent = os.path.dirname(DB_PATH)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")  # better concurrent read performance
    return conn


_SCHEMA_PATH = os.path.join(_HERE, "schema.sql")


def init_db() -> None:
    """Ensure tables exist. Idempotent — safe to call on every startup.

    Resilient by design: a DB hiccup here must not hard-crash the API mid-demo.
    Logs and returns rather than raising; routes that need the DB will surface
    their own errors, but /health and /agent/echo stay up regardless.
    """
    try:
        conn = get_db()
        with open(_SCHEMA_PATH) as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()
        _log.info("DB ready at %s", DB_PATH)
    except Exception as exc:  # noqa: BLE001 — startup must not crash on DB issues
        _log.error("init_db failed (continuing in degraded mode): %s", exc)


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

