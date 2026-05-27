"""E3-T8 — query_recent_defects tool.

Returns defect events on a production line within a recent time window.

Demo note: seed data timestamps are in the future (2026-05-27) relative to
the hackathon run date. The query anchors to the MAX timestamp in the line's
qc_results rather than wall-clock `now`, so seed data always returns results.
"""

from __future__ import annotations

from db.connection import get_db_conn


def query_recent_defects(
    line: str,
    defect_class: str | None = None,
    window: int = 10,
) -> dict:
    """Return defect events on a line in the last `window` minutes.

    Args:
        line: Production line ID, e.g. 'LINE-1'.
        defect_class: Filter to a specific defect class (None = all types).
        window: Look-back window in minutes (default 10).

    Returns:
        {events: [...], total_count, window_minutes, line}
    """
    window_str = f"-{window} minutes"

    with get_db_conn() as conn:
        # Anchor to the latest qc_result timestamp on this line (demo-safe)
        ref = conn.execute(
            """
            SELECT MAX(q.timestamp) AS latest_ts
            FROM qc_results q
            JOIN batches b ON q.batch_id = b.batch_id
            WHERE b.line_id = ?
            """,
            (line,),
        ).fetchone()

        if ref is None or ref["latest_ts"] is None:
            return {"events": [], "total_count": 0, "window_minutes": window, "line": line}

        latest_ts = ref["latest_ts"]

        if defect_class:
            rows = conn.execute(
                """
                SELECT q.result_id, q.batch_id, q.sku_id, q.timestamp,
                       q.defect_type, q.severity, q.confidence_score,
                       b.line_id
                FROM qc_results q
                JOIN batches b ON q.batch_id = b.batch_id
                WHERE b.line_id = ?
                  AND q.defect_type = ?
                  AND q.timestamp >= datetime(?, ?)
                ORDER BY q.timestamp DESC
                """,
                (line, defect_class, latest_ts, window_str),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT q.result_id, q.batch_id, q.sku_id, q.timestamp,
                       q.defect_type, q.severity, q.confidence_score,
                       b.line_id
                FROM qc_results q
                JOIN batches b ON q.batch_id = b.batch_id
                WHERE b.line_id = ?
                  AND q.timestamp >= datetime(?, ?)
                ORDER BY q.timestamp DESC
                """,
                (line, latest_ts, window_str),
            ).fetchall()

        events = [dict(r) for r in rows]

    return {
        "events": events,
        "total_count": len(events),
        "window_minutes": window,
        "line": line,
    }


QUERY_RECENT_DEFECTS_SPEC: dict = {
    "name": "query_recent_defects",
    "description": (
        "Return defect events on a production line in the last N minutes, "
        "ordered by most recent first. Use this to detect escalating defect patterns "
        "and decide whether to escalate or extend the run."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "line": {
                "type": "string",
                "description": "Production line ID, e.g. 'LINE-1', 'LINE-2', 'LINE-3'.",
            },
            "defect_class": {
                "type": "string",
                "description": "Filter to a specific defect class. Omit to return all types.",
                "enum": [
                    "crack",
                    "burn_mark",
                    "shape_variance",
                    "size_out_of_spec",
                    "contamination",
                    "missing_topping",
                    "underbaked",
                ],
            },
            "window": {
                "type": "integer",
                "description": "Look-back window in minutes (default 10).",
                "default": 10,
            },
        },
        "required": ["line"],
    },
}
