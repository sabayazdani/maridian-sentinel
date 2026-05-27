"""E3-T2 — lookup_run_context tool.

Finds the active production run on a given line at a given time.
Uses batches + customers tables; no dependency on E2-T4 queries.py.
"""

from __future__ import annotations

from db.connection import get_db_conn


def lookup_run_context(line: str, ts: str) -> dict:
    """Return the active run context for a production line.

    Args:
        line: Production line identifier, e.g. 'LINE-1'.
        ts: ISO 8601 timestamp of the defect event (used for future multi-run support;
            currently returns the most recent in-progress batch on the line).

    Returns:
        {run_id, sku, customer, target_units, start_time, units_produced_so_far}
        or {error: ...} if no run found.
    """
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT b.batch_id        AS run_id,
                   b.sku_id          AS sku,
                   c.name            AS customer,
                   b.customer_id,
                   b.target_qty      AS target_units,
                   b.started_at      AS start_time,
                   b.produced_qty    AS units_produced_so_far,
                   b.defect_qty,
                   b.line_id,
                   b.status
            FROM batches b
            JOIN customers c ON b.customer_id = c.customer_id
            WHERE b.line_id = ?
              AND b.status = 'in_progress'
            ORDER BY b.started_at DESC
            LIMIT 1
            """,
            (line,),
        ).fetchone()

        if row is None:
            # Fall back to the most recent batch on the line regardless of status
            row = conn.execute(
                """
                SELECT b.batch_id        AS run_id,
                       b.sku_id          AS sku,
                       c.name            AS customer,
                       b.customer_id,
                       b.target_qty      AS target_units,
                       b.started_at      AS start_time,
                       b.produced_qty    AS units_produced_so_far,
                       b.defect_qty,
                       b.line_id,
                       b.status
                FROM batches b
                JOIN customers c ON b.customer_id = c.customer_id
                WHERE b.line_id = ?
                ORDER BY b.started_at DESC
                LIMIT 1
                """,
                (line,),
            ).fetchone()

        if row is None:
            return {"error": f"no run found for line: {line}"}

        return dict(row)


LOOKUP_RUN_CONTEXT_SPEC: dict = {
    "name": "lookup_run_context",
    "description": (
        "Return the active production run context for a line. "
        "Returns run_id (batch ID), sku, customer, target_units, "
        "start_time, and units_produced_so_far."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "line": {
                "type": "string",
                "description": "Production line identifier, e.g. 'LINE-1', 'LINE-2', 'LINE-3'.",
            },
            "ts": {
                "type": "string",
                "description": "ISO 8601 timestamp of the defect event.",
            },
        },
        "required": ["line", "ts"],
    },
}
