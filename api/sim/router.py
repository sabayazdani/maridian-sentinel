"""E2-T3 — CV defect event simulator.

POST /sim/next-defect returns a synthetic DefectEvent, rotating through
all 7 defect classes in order. Used by the frontend SimulatorPanel (E5-T2).
"""

from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter

from contracts import DefectEvent

router = APIRouter(prefix="/sim", tags=["sim"])

# Rotation: (defect_class, severity_hint, line)
# Covers all 7 classes from the realigned contract vocab.
_ROTATION = [
    ("crack",            "functional",  "LINE-1"),
    ("burn_mark",        "functional",  "LINE-3"),
    ("shape_variance",   "cosmetic",    "LINE-2"),
    ("size_out_of_spec", "cosmetic",    "LINE-1"),
    ("contamination",    "food_safety", "LINE-2"),
    ("missing_topping",  "cosmetic",    "LINE-3"),
    ("underbaked",       "functional",  "LINE-1"),
]

# Placeholder images — placehold.co renders reliably without any static assets.
# Colours mirror the design token palette (tailwind.config.ts).
_IMAGE_URLS: dict[str, str] = {
    "crack":            "https://placehold.co/640x400/8b3a1a/ffffff?text=crack",
    "burn_mark":        "https://placehold.co/640x400/633806/ffffff?text=burn+mark",
    "shape_variance":   "https://placehold.co/640x400/27500a/ffffff?text=shape+variance",
    "size_out_of_spec": "https://placehold.co/640x400/0c447c/ffffff?text=size+out+of+spec",
    "contamination":    "https://placehold.co/640x400/a32d2d/ffffff?text=contamination",
    "missing_topping":  "https://placehold.co/640x400/5f5e5a/ffffff?text=missing+topping",
    "underbaked":       "https://placehold.co/640x400/633806/ffffff?text=underbaked",
}

# Module-level counter — resets on server restart, which is fine for a demo.
_counter = itertools.count()
_SIM_RUN_ID = f"sim-{uuid.uuid4().hex[:8]}"


@router.post("/next-defect", response_model=DefectEvent)
async def next_defect() -> DefectEvent:
    """Return the next synthetic defect event, cycling through all 7 types."""
    n = next(_counter)
    defect_class, severity_hint, line = _ROTATION[n % len(_ROTATION)]
    return DefectEvent(
        event_id=f"evt_{n:04d}_{uuid.uuid4().hex[:6]}",
        image_url=_IMAGE_URLS[defect_class],
        defect_class=defect_class,
        severity_hint=severity_hint,
        line=line,
        run_id=_SIM_RUN_ID,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
