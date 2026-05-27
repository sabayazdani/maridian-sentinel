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


# ---------------------------------------------------------------------------
# Convenience queries — used by the tool layer and E2-T4 data access layer
# ---------------------------------------------------------------------------

def fetch_batch(batch_id: str) -> sqlite3.Row | None:
    """Return a single batch row joined with product and customer names."""
    with get_db_conn() as conn:
        return conn.execute(
            """
            SELECT b.*, p.name AS product_name, c.name AS customer_name
            FROM batches b
            JOIN products  p ON b.sku_id      = p.sku_id
            JOIN customers c ON b.customer_id = c.customer_id
            WHERE b.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()


def fetch_customer_spec(customer_id: str, sku_id: str) -> sqlite3.Row | None:
    """Return the spec row for a given customer + SKU pair."""
    with get_db_conn() as conn:
        return conn.execute(
            """
            SELECT cs.*, c.name AS customer_name, p.name AS product_name
            FROM customer_specs cs
            JOIN customers c ON cs.customer_id = c.customer_id
            JOIN products  p ON cs.sku_id      = p.sku_id
            WHERE cs.customer_id = ? AND cs.sku_id = ?
            """,
            (customer_id, sku_id),
        ).fetchone()


def fetch_active_batches() -> list[sqlite3.Row]:
    """Return all in-progress batches ordered by defect rate descending."""
    with get_db_conn() as conn:
        return conn.execute(
            """
            SELECT b.*, p.name AS product_name, c.name AS customer_name,
                   ROUND(100.0 * b.defect_qty / NULLIF(b.produced_qty, 0), 2) AS defect_pct,
                   ROUND(cs.max_defect_pct * 100, 2) AS sla_threshold_pct
            FROM batches b
            JOIN products      p  ON b.sku_id      = p.sku_id
            JOIN customers     c  ON b.customer_id = c.customer_id
            JOIN customer_specs cs ON cs.customer_id = b.customer_id
                                  AND cs.sku_id      = b.sku_id
            WHERE b.status = 'in_progress'
            ORDER BY defect_pct DESC
            """,
        ).fetchall()
