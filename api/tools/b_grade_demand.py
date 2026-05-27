"""E3-T5 — check_b_grade_demand tool.

Demo-friendly hardcoded demand table — no b_grade_demand table in the schema.
Demand represents wholesale/foodservice buyers who will take cosmetically-imperfect
units at a discount. Zeros when no demand exists for that SKU.
"""

from __future__ import annotations

# B-grade demand by SKU. Based on seed customer data:
# SKU-001/002 (muffins): Second Harvest food bank accepts at discount
# SKU-003 (naan): Tim Hortons bulk tray, foodservice flexible
# SKU-004 (bagels): no active B-grade buyer in this run
# SKU-005 (flatbread): Bulk Barn accepts
# SKU-006 (buns): Second Harvest + Bulk Barn
_DEMAND_BY_SKU: dict[str, dict] = {
    "SKU-001": {
        "units_needed": 200,
        "ppu_b_grade": 0.65,
        "deadline": "2026-05-29T23:59:00",
        "buyer": "Second Harvest",
    },
    "SKU-002": {
        "units_needed": 150,
        "ppu_b_grade": 0.62,
        "deadline": "2026-05-29T23:59:00",
        "buyer": "Second Harvest",
    },
    "SKU-003": {
        "units_needed": 300,
        "ppu_b_grade": 0.85,
        "deadline": "2026-05-28T23:59:00",
        "buyer": "Tim Hortons (bulk tray)",
    },
    "SKU-004": {
        "units_needed": 0,
        "ppu_b_grade": 0.0,
        "deadline": None,
        "buyer": None,
    },
    "SKU-005": {
        "units_needed": 100,
        "ppu_b_grade": 0.70,
        "deadline": "2026-05-30T23:59:00",
        "buyer": "Bulk Barn",
    },
    "SKU-006": {
        "units_needed": 180,
        "ppu_b_grade": 0.55,
        "deadline": "2026-05-28T23:59:00",
        "buyer": "Second Harvest",
    },
}

_ZERO_DEMAND = {"units_needed": 0, "ppu_b_grade": 0.0, "deadline": None, "buyer": None}


def check_b_grade_demand(sku: str, region: str = "ontario") -> dict:
    """Return B-grade demand for a SKU in a region.

    Args:
        sku: SKU ID, e.g. 'SKU-001'.
        region: Region identifier (currently single-region demo; ignored).

    Returns:
        {units_needed, ppu_b_grade, deadline, buyer}
        units_needed=0 and ppu_b_grade=0.0 when no demand.
    """
    return dict(_DEMAND_BY_SKU.get(sku, _ZERO_DEMAND))


CHECK_B_GRADE_DEMAND_SPEC: dict = {
    "name": "check_b_grade_demand",
    "description": (
        "Check current B-grade demand for a SKU. "
        "Returns units_needed, price-per-unit for B-grade channel, "
        "and deadline. Returns zeros when no demand exists."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sku": {
                "type": "string",
                "description": "SKU ID, e.g. 'SKU-001'.",
            },
            "region": {
                "type": "string",
                "description": "Region identifier (e.g. 'ontario'). Currently single-region.",
                "default": "ontario",
            },
        },
        "required": ["sku"],
    },
}
