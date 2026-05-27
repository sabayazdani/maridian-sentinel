"""E3-T10 — propose_recovery_action tool.

Given a breached batch and unit shortfall, propose 1–3 recovery options.
Options are ordered: extend (if raw materials allow) → substitute → partial_ship.
partial_ship is always included as the last-resort option.

Depends on inventory.py (E3-T6) for raw material check.
"""

from __future__ import annotations

from tools.inventory import lookup_inventory

# Cost assumptions per action type (USD per unit of additional production)
_EXTEND_COST_PER_UNIT = 0.12   # overtime + energy overhead
_SUBSTITUTE_COST_PER_UNIT = 0.08   # alt SKU sourcing cost
_PARTIAL_SHIP_COST_PER_UNIT = 0.05  # logistics + admin for partial order


def propose_recovery_action(batch: dict, shortfall: int) -> list:
    """Propose 1–3 recovery options for a batch with a unit shortfall.

    Args:
        batch: Ledger entry dict from track_batch_fulfillment — must include
               batch_id, sku, target_units, produced_prime, discarded.
        shortfall: Units short of target (target_units - produced_prime).

    Returns:
        List of 1–3 {type, units, estimated_time_min, raw_material_ok, cost_estimate_usd, recommended}.
        Ordered best → last-resort. Always non-empty.
    """
    sku = batch.get("sku", "")
    batch_id = batch.get("batch_id", "")
    target_units = batch.get("target_units", 0)

    if shortfall <= 0:
        shortfall = max(target_units - batch.get("produced_prime", 0), 0)

    options: list[dict] = []

    # ── Option 1: extend the run ──────────────────────────────────────────────
    inv = lookup_inventory(sku)
    raw = inv.get("raw_materials_available_for_run_extension", {})
    raw_units = raw.get("available_units", 0) if isinstance(raw, dict) else 0
    raw_ok = raw_units >= shortfall

    if raw_ok and shortfall > 0:
        options.append({
            "type": "extend",
            "units": shortfall,
            "estimated_time_min": max(30, shortfall // 10),  # ~10 units/min production estimate
            "raw_material_ok": True,
            "cost_estimate_usd": round(shortfall * _EXTEND_COST_PER_UNIT, 2),
            "recommended": True,
            "rationale": (
                f"Sufficient raw materials ({raw_units} units available). "
                f"Extend by ~{max(30, shortfall // 10)} min to recover {shortfall} units."
            ),
        })
    elif shortfall > 0:
        # Partial extend — produce as much as raw materials allow
        extendable = min(raw_units, shortfall) if raw_units > 0 else 0
        if extendable > 0:
            options.append({
                "type": "extend",
                "units": extendable,
                "estimated_time_min": max(20, extendable // 10),
                "raw_material_ok": False,
                "cost_estimate_usd": round(extendable * _EXTEND_COST_PER_UNIT, 2),
                "recommended": False,
                "rationale": (
                    f"Partial extend only — raw materials cover {extendable} of {shortfall} units needed."
                ),
            })

    # ── Option 2: substitute with nearest SKU ────────────────────────────────
    sub_sku = _SUBSTITUTE_SKU.get(sku)
    if sub_sku and shortfall > 0:
        sub_inv = lookup_inventory(sub_sku)
        sub_finished = sub_inv.get("finished_units", 0)
        sub_units = min(sub_finished, shortfall)
        if sub_units > 0:
            options.append({
                "type": "substitute",
                "units": sub_units,
                "estimated_time_min": 15,  # picking + relabelling
                "raw_material_ok": True,
                "cost_estimate_usd": round(sub_units * _SUBSTITUTE_COST_PER_UNIT, 2),
                "recommended": len(options) == 0,  # recommended only if extend not possible
                "rationale": f"Use {sub_units} finished units of {sub_sku} as substitute.",
                "substitute_sku": sub_sku,
            })

    # ── Option 3: partial ship (always available) ────────────────────────────
    produced_prime = batch.get("produced_prime", target_units - shortfall)
    fill_pct = round(produced_prime / target_units * 100, 1) if target_units > 0 else 0.0
    options.append({
        "type": "partial_ship",
        "units": produced_prime,
        "estimated_time_min": 10,
        "raw_material_ok": True,
        "cost_estimate_usd": round(produced_prime * _PARTIAL_SHIP_COST_PER_UNIT, 2),
        "recommended": len(options) == 0,  # last resort
        "rationale": (
            f"Ship {produced_prime} prime units ({fill_pct}% of order). "
            "Notify customer of shortfall — see draft_fulfillment_update."
        ),
    })

    return options


# Nearest substitute SKU map (same category, interchangeable for demo)
_SUBSTITUTE_SKU: dict[str, str] = {
    "SKU-001": "SKU-002",  # Classic Muffin ↔ Whole Wheat Muffin
    "SKU-002": "SKU-001",
    "SKU-003": "SKU-005",  # Naan ↔ Flatbread (both flatbreads)
    "SKU-005": "SKU-003",
    "SKU-004": "SKU-006",  # Mini Bagel ↔ Slider Bun (small rounded)
    "SKU-006": "SKU-004",
}


PROPOSE_RECOVERY_ACTION_SPEC: dict = {
    "name": "propose_recovery_action",
    "description": (
        "Propose 1–3 recovery options for a batch that is short of its target. "
        "Options are: extend (if raw materials allow), substitute (nearest SKU), "
        "and partial_ship (always available as last resort). "
        "Returns ranked options with cost estimates and rationale."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "batch": {
                "type": "object",
                "description": (
                    "Batch ledger entry from track_batch_fulfillment. "
                    "Must include: batch_id, sku, target_units, produced_prime, discarded."
                ),
            },
            "shortfall": {
                "type": "integer",
                "description": "Units short of target (target_units - produced_prime).",
            },
        },
        "required": ["batch", "shortfall"],
    },
}
