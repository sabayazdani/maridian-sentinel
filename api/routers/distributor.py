"""Distributor-portal API routes.

Mirrors the shape of routers/production.py, exposing the distributor-flavored
seed tables (`involved_customers`, `dist_actions`) plus an enriched line
status view that surfaces "what customer is at risk on this line".

Endpoints:
  GET /lines/dist-status                          all lines + count of affected customers
  GET /problems/{problem_id}/involved-customers   customers downstream of a problem
  GET /problems/{problem_id}/dist-actions         distributor action options for a problem
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from db.connection import get_db_conn

router = APIRouter()


# ── /lines/dist-status ───────────────────────────────────────────────────────

@router.get("/lines/dist-status")
def list_lines_dist_status() -> list[dict]:
    """All production lines + a count of customers downstream affected by
    active (non-resolved) problems on that line.

    Same `status` field shape as /lines so the distributor portal can reuse
    the same client logic; just adds `affected_customers` for richer rows.
    """
    # Two LEFT JOINs row-multiply, so count DISTINCT problem_id / customer name
    # instead of raw rows.
    sql = """
        SELECT
          ls.line_id,
          ls.status,
          COUNT(DISTINCT CASE WHEN p.status != 'resolved' THEN p.problem_id END) AS active_problems,
          COUNT(DISTINCT CASE WHEN p.status != 'resolved' THEN ic.name END)      AS affected_customers
        FROM line_status ls
        LEFT JOIN problems p             ON p.line_id = ls.line_id
        LEFT JOIN involved_customers ic  ON ic.problem_id = p.problem_id
        GROUP BY ls.line_id, ls.status
        ORDER BY ls.line_id
    """
    with get_db_conn() as db:
        rows = db.execute(sql).fetchall()
    return [dict(r) for r in rows]


# ── /problems/{pid}/involved-customers ───────────────────────────────────────

@router.get("/problems/{problem_id}/involved-customers")
def get_involved_customers(problem_id: str) -> list[dict]:
    """Customers downstream of a problem, ordered high → mid → low priority."""
    with get_db_conn() as db:
        _assert_problem_exists(db, problem_id)
        rows = db.execute(
            """
            SELECT id, name, deadline, station, priority
            FROM involved_customers
            WHERE problem_id = ?
            ORDER BY CASE priority WHEN 'high' THEN 1 WHEN 'mid' THEN 2 ELSE 3 END,
                     deadline ASC
            """,
            (problem_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── /problems/{pid}/dist-actions ─────────────────────────────────────────────

@router.get("/problems/{problem_id}/dist-actions")
def get_distributor_actions(problem_id: str) -> list[dict]:
    """Distributor-facing action options for a problem, ordered good → bad."""
    with get_db_conn() as db:
        _assert_problem_exists(db, problem_id)
        rows = db.execute(
            """
            SELECT id, name, work, quality
            FROM dist_actions
            WHERE problem_id = ?
            ORDER BY CASE quality WHEN 'good' THEN 1 WHEN 'semigood' THEN 2 ELSE 3 END
            """,
            (problem_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── helpers ───────────────────────────────────────────────────────────────────

def _assert_problem_exists(db, problem_id: str) -> None:
    row = db.execute(
        "SELECT 1 FROM problems WHERE problem_id = ?", (problem_id,)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Problem not found")
