"""E3-T9 — track_batch_fulfillment tool.

Reads from batches + customer_specs to compute a fulfillment ledger entry.
Updates batch status to 'at_risk' when the defect rate breaches the SLA.

No separate batch_ledger table in the schema — the batches table IS the
ledger. This tool reads + updates it in one transaction and returns a
structure matching contracts.BatchLedgerEntry.
"""

from __future__ import annotations

from db.connection import get_db_conn


def track_batch_fulfillment(batch_id: str) -> dict:
    """Return the fulfillment ledger entry for a batch and flag SLA breaches.

    Updates batches.status to 'at_risk' when defect_qty/produced_qty >= max_defect_pct.

    Args:
        batch_id: Batch ID, e.g. 'BATCH-001'.

    Returns:
        {batch_id, customer, sku, target_units, produced_prime, produced_b_grade,
         discarded, fulfillment_pct, sla_threshold, breached}
        or {error: ...} if batch not found.
    """
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT b.batch_id,
                   c.name            AS customer,
                   b.sku_id          AS sku,
                   b.target_qty      AS target_units,
                   b.produced_qty,
                   b.defect_qty,
                   b.status,
                   cs.max_defect_pct AS sla_threshold
            FROM batches b
            JOIN customers     c  ON b.customer_id  = c.customer_id
            JOIN customer_specs cs ON cs.customer_id = b.customer_id
                                  AND cs.sku_id      = b.sku_id
            WHERE b.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()

        if row is None:
            return {"error": f"batch not found: {batch_id}"}

        produced_qty = row["produced_qty"]
        defect_qty = row["defect_qty"]
        target_units = row["target_units"]
        sla_threshold = row["sla_threshold"]

        produced_prime = max(produced_qty - defect_qty, 0)
        produced_b_grade = 0  # not tracked separately in schema
        discarded = defect_qty

        defect_rate = defect_qty / produced_qty if produced_qty > 0 else 0.0
        fulfillment_pct = round(produced_prime / target_units * 100, 2) if target_units > 0 else 0.0
        breached = defect_rate >= sla_threshold

        # Update batch status if breach detected and still marked in_progress
        if breached and row["status"] == "in_progress":
            conn.execute(
                "UPDATE batches SET status = 'at_risk' WHERE batch_id = ?",
                (batch_id,),
            )

    return {
        "batch_id": batch_id,
        "customer": row["customer"],
        "sku": row["sku"],
        "target_units": target_units,
        "produced_prime": produced_prime,
        "produced_b_grade": produced_b_grade,
        "discarded": discarded,
        "fulfillment_pct": fulfillment_pct,
        "sla_threshold": sla_threshold,
        "breached": breached,
        "defect_rate": round(defect_rate, 4),
    }


TRACK_BATCH_FULFILLMENT_SPEC: dict = {
    "name": "track_batch_fulfillment",
    "description": (
        "Return the fulfillment ledger entry for a batch and flag SLA breaches. "
        "Marks the batch 'at_risk' when the defect rate exceeds the customer SLA threshold. "
        "Returns produced_prime units, discarded units, fulfillment %, and breached flag."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "batch_id": {
                "type": "string",
                "description": "Batch ID, e.g. 'BATCH-001'.",
            },
        },
        "required": ["batch_id"],
    },
}
