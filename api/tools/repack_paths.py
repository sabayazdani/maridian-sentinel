"""E3-T4 — query_repack_paths tool.

Returns available repack options for a customer × SKU pair.
A repack path exists when customer_specs.repack_approved = 1.
Pack format alternatives and pricing are derived from the products table
plus hardcoded lead-time and premium/discount estimates.
"""

from __future__ import annotations

from db.connection import get_db_conn

# Repack format options per primary pack format.
# (alt_format, unit_premium_or_discount, lead_time_min)
# Positive = premium over standard price; negative = discount.
_REPACK_OPTIONS: dict[str, list[dict]] = {
    "6-pack": [
        {"format": "bulk-tray", "unit_premium_or_discount": -0.08, "lead_time_min": 20},
        {"format": "12-pack", "unit_premium_or_discount": 0.04, "lead_time_min": 35},
    ],
    "12-pack": [
        {"format": "bulk-tray", "unit_premium_or_discount": -0.10, "lead_time_min": 20},
        {"format": "6-pack", "unit_premium_or_discount": -0.02, "lead_time_min": 30},
    ],
    "24-pack": [
        {"format": "bulk-tray", "unit_premium_or_discount": -0.12, "lead_time_min": 25},
        {"format": "12-pack", "unit_premium_or_discount": -0.05, "lead_time_min": 40},
    ],
    "bulk-tray": [
        {"format": "24-pack", "unit_premium_or_discount": 0.05, "lead_time_min": 45},
    ],
    "single": [
        {"format": "bulk-tray", "unit_premium_or_discount": -0.15, "lead_time_min": 15},
    ],
}


def query_repack_paths(sku: str, customer: str) -> list:
    """Return repack options for a customer × SKU pair.

    Args:
        sku: SKU ID, e.g. 'SKU-001'.
        customer: Customer ID ('CUST-001') or name ('Loblaws').

    Returns:
        List of {format, unit_premium_or_discount, lead_time_min}.
        Empty list if repack is not approved or no spec found.
    """
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT cs.repack_approved, p.pack_format
            FROM customer_specs cs
            JOIN customers c ON cs.customer_id = c.customer_id
            JOIN products  p ON cs.sku_id      = p.sku_id
            WHERE cs.sku_id = ?
              AND (cs.customer_id = ? OR c.name = ?)
            """,
            (sku, customer, customer),
        ).fetchone()

    if row is None or not row["repack_approved"]:
        return []

    return [dict(opt) for opt in _REPACK_OPTIONS.get(row["pack_format"], [])]


QUERY_REPACK_PATHS_SPEC: dict = {
    "name": "query_repack_paths",
    "description": (
        "Return available repack format options for a customer × SKU pair. "
        "Each option includes the alt format, unit price premium/discount, "
        "and lead time in minutes. Returns an empty list when repack is not approved."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sku": {
                "type": "string",
                "description": "SKU ID, e.g. 'SKU-001'.",
            },
            "customer": {
                "type": "string",
                "description": "Customer ID (e.g. 'CUST-001') or name (e.g. 'Loblaws').",
            },
        },
        "required": ["sku", "customer"],
    },
}
