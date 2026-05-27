"""E3-T6 — lookup_inventory tool.

No dedicated inventory table in the schema. finished_units is derived from
batches (produced_qty - defect_qty). Raw-material capacity and next-run schedule
are hardcoded demo values consistent with the 6 seed SKUs.
"""

from __future__ import annotations

from db.connection import get_db_conn

# Raw material stock per SKU (units-equivalent that can be produced without restocking)
_RAW_MATERIALS: dict[str, dict] = {
    "SKU-001": {"available_units": 800, "note": "flour + yeast stock sufficient for ~3 batches"},
    "SKU-002": {"available_units": 600, "note": "whole wheat in silo, ~2.5 batches"},
    "SKU-003": {"available_units": 400, "note": "naan dough in ferment, ~2 batches"},
    "SKU-004": {"available_units": 1200, "note": "bagel dough ample, ~4 batches"},
    "SKU-005": {"available_units": 300, "note": "sourdough starter limited, ~1.5 batches"},
    "SKU-006": {"available_units": 700, "note": "brioche butter stock ok, ~2.5 batches"},
}

# Next scheduled production run per SKU (ISO 8601)
_NEXT_RUNS: dict[str, str] = {
    "SKU-001": "2026-05-27T14:00:00",
    "SKU-002": "2026-05-27T16:00:00",
    "SKU-003": "2026-05-27T13:00:00",
    "SKU-004": "2026-05-27T15:00:00",
    "SKU-005": "2026-05-28T08:00:00",
    "SKU-006": "2026-05-27T18:00:00",
}


def lookup_inventory(sku: str, window: str = "shift") -> dict:
    """Return inventory snapshot for a SKU.

    Args:
        sku: SKU ID, e.g. 'SKU-001'.
        window: Look-back window — 'shift' | 'day' | 'week'.
                Currently all return the same shift-level data.

    Returns:
        {finished_units, raw_materials_available_for_run_extension, next_scheduled_run}
    """
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(b.produced_qty - b.defect_qty), 0) AS finished_units
            FROM batches b
            WHERE b.sku_id = ?
              AND b.status IN ('in_progress', 'completed')
            """,
            (sku,),
        ).fetchone()

    finished_units = int(row["finished_units"]) if row else 0
    raw_materials = dict(_RAW_MATERIALS.get(sku, {"available_units": 500, "note": "estimated"}))
    next_run = _NEXT_RUNS.get(sku, "2026-05-27T14:00:00")

    return {
        "finished_units": finished_units,
        "raw_materials_available_for_run_extension": raw_materials,
        "next_scheduled_run": next_run,
        "sku": sku,
        "window": window,
    }


LOOKUP_INVENTORY_SPEC: dict = {
    "name": "lookup_inventory",
    "description": (
        "Return inventory snapshot for a SKU: finished units on hand, "
        "raw material capacity for a run extension, and next scheduled run time."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sku": {
                "type": "string",
                "description": "SKU ID, e.g. 'SKU-001'.",
            },
            "window": {
                "type": "string",
                "description": "Look-back window: 'shift', 'day', or 'week'.",
                "enum": ["shift", "day", "week"],
                "default": "shift",
            },
        },
        "required": ["sku"],
    },
}
