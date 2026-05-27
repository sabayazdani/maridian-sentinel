"""E2-T4 — Data access layer for FGF Sentinel.

Single module that wraps every DB read and write.
All reads return Pydantic models — never raw sqlite3.Row.
Import from this module; never import sqlite3 anywhere else in the API.

Usage:
    from db.queries import get_batch, get_defect_rate, log_decision
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel

from db.connection import get_db_conn


# ── Query result models ───────────────────────────────────────────────────────

class BatchRow(BaseModel):
    batch_id: str
    sku_id: str
    customer_id: str
    line_id: str
    target_qty: int
    produced_qty: int
    defect_qty: int
    status: str
    started_at: str
    expected_completion: str
    product_name: str
    customer_name: str


class CustomerSpecRow(BaseModel):
    spec_id: int
    customer_id: str
    sku_id: str
    max_defect_pct: float
    repack_approved: bool
    b_grade_approved: bool
    customer_name: str
    product_name: str


class DefectRateRow(BaseModel):
    batch_id: str
    line_id: str
    produced_qty: int
    defect_qty: int
    defect_pct: float
    sla_threshold_pct: float
    repack_approved: bool
    b_grade_approved: bool
    sla_breached: bool


class QcResultRow(BaseModel):
    result_id: int
    batch_id: str
    sku_id: str
    timestamp: str
    defect_type: str
    severity: str
    confidence_score: float


class DecisionRow(BaseModel):
    decision_id: int
    batch_id: str
    recommended_action: str
    reasoning: str
    status: str
    created_at: str


# ── Read queries ──────────────────────────────────────────────────────────────

def get_batch(batch_id: str) -> BatchRow | None:
    """Return a batch joined with product and customer names, or None."""
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT b.*, p.name AS product_name, c.name AS customer_name
            FROM batches b
            JOIN products  p ON b.sku_id      = p.sku_id
            JOIN customers c ON b.customer_id = c.customer_id
            WHERE b.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()
    return BatchRow(**dict(row)) if row else None


def get_customer_spec(customer_id: str, sku_id: str) -> CustomerSpecRow | None:
    """Return the spec for a customer+SKU pair, or None if not configured."""
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT cs.*, c.name AS customer_name, p.name AS product_name
            FROM customer_specs cs
            JOIN customers c ON cs.customer_id = c.customer_id
            JOIN products  p ON cs.sku_id      = p.sku_id
            WHERE cs.customer_id = ? AND cs.sku_id = ?
            """,
            (customer_id, sku_id),
        ).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["repack_approved"] = bool(d["repack_approved"])
    d["b_grade_approved"] = bool(d["b_grade_approved"])
    return CustomerSpecRow(**d)


def get_active_batches() -> list[BatchRow]:
    """Return all in-progress batches, most recently started first."""
    with get_db_conn() as conn:
        rows = conn.execute(
            """
            SELECT b.*, p.name AS product_name, c.name AS customer_name
            FROM batches b
            JOIN products  p ON b.sku_id      = p.sku_id
            JOIN customers c ON b.customer_id = c.customer_id
            WHERE b.status = 'in_progress'
            ORDER BY b.started_at DESC
            """,
        ).fetchall()
    return [BatchRow(**dict(r)) for r in rows]


def get_defect_rate(batch_id: str) -> DefectRateRow | None:
    """Return live defect rate vs SLA threshold for a batch."""
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT
                b.batch_id,
                b.line_id,
                b.produced_qty,
                b.defect_qty,
                ROUND(100.0 * b.defect_qty / NULLIF(b.produced_qty, 0), 2) AS defect_pct,
                ROUND(cs.max_defect_pct * 100, 2)                          AS sla_threshold_pct,
                cs.repack_approved,
                cs.b_grade_approved,
                CASE WHEN b.defect_qty * 1.0 / NULLIF(b.produced_qty, 0) >= cs.max_defect_pct
                     THEN 1 ELSE 0 END AS sla_breached
            FROM batches b
            JOIN customer_specs cs ON cs.customer_id = b.customer_id
                                  AND cs.sku_id      = b.sku_id
            WHERE b.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["repack_approved"] = bool(d["repack_approved"])
    d["b_grade_approved"] = bool(d["b_grade_approved"])
    d["sla_breached"] = bool(d["sla_breached"])
    return DefectRateRow(**d)


def get_recent_defects(
    batch_id: str,
    window_minutes: int = 10,
    defect_class: str | None = None,
) -> list[QcResultRow]:
    """Return defect events within the last window_minutes, newest first.

    Optionally filter to a single defect_class.
    Used by E3-T8 query_recent_defects tool.
    """
    window = f"-{window_minutes} minutes"
    with get_db_conn() as conn:
        if defect_class:
            rows = conn.execute(
                """
                SELECT * FROM qc_results
                WHERE batch_id   = ?
                  AND defect_type = ?
                  AND timestamp  >= datetime('now', ?)
                ORDER BY timestamp DESC
                """,
                (batch_id, defect_class, window),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM qc_results
                WHERE batch_id  = ?
                  AND timestamp >= datetime('now', ?)
                ORDER BY timestamp DESC
                """,
                (batch_id, window),
            ).fetchall()
    return [QcResultRow(**dict(r)) for r in rows]


def get_decision_history(batch_id: str) -> list[DecisionRow]:
    """Return all decisions for a batch in chronological order."""
    with get_db_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM decision_log WHERE batch_id = ? ORDER BY created_at",
            (batch_id,),
        ).fetchall()
    return [DecisionRow(**dict(r)) for r in rows]


# ── Write queries ─────────────────────────────────────────────────────────────

def log_decision(
    batch_id: str,
    recommended_action: str,
    reasoning: str,
    status: str = "pending",
) -> int:
    """Insert a decision_log row and return the new decision_id."""
    with get_db_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO decision_log
                (batch_id, recommended_action, reasoning, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                recommended_action,
                reasoning,
                status,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        return cur.lastrowid  # type: ignore[return-value]


def update_decision_status(decision_id: int, status: str) -> None:
    """Flip a decision to accepted | overridden | expired."""
    with get_db_conn() as conn:
        conn.execute(
            "UPDATE decision_log SET status = ? WHERE decision_id = ?",
            (status, decision_id),
        )


def update_batch_status(batch_id: str, status: str) -> None:
    """Update a batch lifecycle status (in_progress → at_risk / completed / failed)."""
    with get_db_conn() as conn:
        conn.execute(
            "UPDATE batches SET status = ? WHERE batch_id = ?",
            (status, batch_id),
        )


def increment_batch_counts(batch_id: str, *, is_defect: bool) -> None:
    """Bump produced_qty and optionally defect_qty for one QC event."""
    with get_db_conn() as conn:
        if is_defect:
            conn.execute(
                """UPDATE batches
                   SET produced_qty = produced_qty + 1,
                       defect_qty   = defect_qty   + 1
                   WHERE batch_id = ?""",
                (batch_id,),
            )
        else:
            conn.execute(
                "UPDATE batches SET produced_qty = produced_qty + 1 WHERE batch_id = ?",
                (batch_id,),
            )
