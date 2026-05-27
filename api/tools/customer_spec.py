"""E3-T3 — lookup_customer_spec tool.

Returns the defect tolerance spec for a customer × SKU pair.
Accepts either customer_id ('CUST-001') or customer name ('Loblaws').

Schema note: customer_specs has one max_defect_pct threshold (not separate
cosmetic/structural). Derived fields:
  cosmetic_tolerance  = max_defect_pct          (the SLA threshold)
  structural_tolerance = max_defect_pct * 0.5   (functional defects get tighter treatment)
  sla_fill_rate        = 1.0 - max_defect_pct   (expected prime-unit fill rate)
  alt_pack_formats     = [primary pack] + ['bulk-tray'] when b_grade_approved
"""

from __future__ import annotations

from db.connection import get_db_conn

_DEFAULT_SPEC = {
    "cosmetic_tolerance": 0.05,
    "structural_tolerance": 0.025,
    "repack_allowed": True,
    "b_grade_allowed": False,
    "sla_fill_rate": 0.95,
    "alt_pack_formats": ["bulk-tray"],
    "note": "default fallback — no spec found for this sku/customer pair",
}


def lookup_customer_spec(sku: str, customer: str) -> dict:
    """Return defect tolerance spec for a customer × SKU pair.

    Args:
        sku: SKU ID, e.g. 'SKU-001'.
        customer: Customer ID ('CUST-001') or name ('Loblaws').

    Returns:
        {cosmetic_tolerance, structural_tolerance, repack_allowed,
         b_grade_allowed, sla_fill_rate, alt_pack_formats}
        Falls back to defaults if no matching spec row found.
    """
    with get_db_conn() as conn:
        row = conn.execute(
            """
            SELECT cs.max_defect_pct,
                   cs.repack_approved,
                   cs.b_grade_approved,
                   c.name    AS customer_name,
                   c.customer_id,
                   p.name    AS product_name,
                   p.pack_format
            FROM customer_specs cs
            JOIN customers c ON cs.customer_id = c.customer_id
            JOIN products  p ON cs.sku_id      = p.sku_id
            WHERE cs.sku_id = ?
              AND (cs.customer_id = ? OR c.name = ?)
            """,
            (sku, customer, customer),
        ).fetchone()

    if row is None:
        return dict(_DEFAULT_SPEC)

    max_defect_pct = row["max_defect_pct"]
    pack_format = row["pack_format"]
    alt_formats: list[str] = [pack_format]
    if row["b_grade_approved"] and pack_format != "bulk-tray":
        alt_formats.append("bulk-tray")

    return {
        "cosmetic_tolerance": max_defect_pct,
        "structural_tolerance": round(max_defect_pct * 0.5, 4),
        "repack_allowed": bool(row["repack_approved"]),
        "b_grade_allowed": bool(row["b_grade_approved"]),
        "sla_fill_rate": round(1.0 - max_defect_pct, 4),
        "alt_pack_formats": alt_formats,
        "customer_name": row["customer_name"],
        "product_name": row["product_name"],
    }


LOOKUP_CUSTOMER_SPEC_SPEC: dict = {
    "name": "lookup_customer_spec",
    "description": (
        "Return the quality spec for a customer × SKU pair: defect tolerances, "
        "repack and B-grade approval, SLA fill rate, and alt pack formats. "
        "Falls back to safe defaults when no contract row exists."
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
                "description": "Customer ID (e.g. 'CUST-001') or customer name (e.g. 'Loblaws').",
            },
        },
        "required": ["sku", "customer"],
    },
}
