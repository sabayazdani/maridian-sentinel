"""E3-T7 — calculate_recovery_value tool.

Pure function; no DB, no external calls.

Assumptions (baked in):
- Disposal cost per discarded unit: $0.05 (waste handling fee).
- vs_discard_delta = total_recovery + (units * disposal_cost)
  i.e., what you gain vs the discard scenario where you pay disposal AND get nothing.
- ppu_recovery must be supplied by the caller (from b-grade demand or repack quote).
"""

from __future__ import annotations

_DISPOSAL_COST_PER_UNIT = 0.05


def calculate_recovery_value(
    units: int,
    ppu_recovery: float,
    action: str = "b_grade",
    sku: str = "",
) -> dict:
    """Calculate the monetary recovery value for a set of defective units.

    Args:
        units: Number of units to recover.
        ppu_recovery: Price per unit in the recovery channel (B-grade, repack, etc.).
        action: Recovery action type for context label.
        sku: SKU ID (informational only).

    Returns:
        {ppu_recovery, recovery_value_usd, vs_discard_delta_usd}
    """
    total_recovery = round(units * ppu_recovery, 2)
    discard_cost = round(units * _DISPOSAL_COST_PER_UNIT, 2)
    vs_discard_delta = round(total_recovery + discard_cost, 2)

    return {
        "ppu_recovery": ppu_recovery,
        "recovery_value_usd": total_recovery,
        "vs_discard_delta_usd": vs_discard_delta,
        "units": units,
        "action": action,
    }


CALCULATE_RECOVERY_VALUE_SPEC: dict = {
    "name": "calculate_recovery_value",
    "description": (
        "Pure function. Calculate the monetary recovery value for defective units "
        "versus discarding them. Returns ppu_recovery, recovery_value_usd, and "
        "vs_discard_delta_usd (recovery gain over full discard including disposal cost)."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "units": {
                "type": "integer",
                "description": "Number of units to recover.",
            },
            "ppu_recovery": {
                "type": "number",
                "description": "Price per unit in the recovery channel (e.g. B-grade price, repack sale price).",
            },
            "action": {
                "type": "string",
                "description": "Recovery action type for context (e.g. 'b_grade', 'repack').",
                "enum": ["b_grade", "repack", "partial_ship", "extend_run", "other"],
            },
            "sku": {
                "type": "string",
                "description": "SKU ID for context (optional).",
            },
        },
        "required": ["units", "ppu_recovery"],
    },
}
