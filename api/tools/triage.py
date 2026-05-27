"""E3-T1 — triage_defect tool.

Deterministic classification: no DB, no external calls.
Maps defect_class + severity_hint to a canonical triage result.
"""

from __future__ import annotations

from typing import Literal

DefectClass = Literal[
    "cracked_muffin",
    "burned_naan",
    "misshapen_cookie",
    "undersized_donut",
    "contaminated_bread",
]

DefectSeverity = Literal["cosmetic", "functional", "food_safety"]

# Ground-truth severity per defect class.
# severity_hint from the CV model is advisory; this table is authoritative.
_SEVERITY: dict[str, DefectSeverity] = {
    "contaminated_bread": "food_safety",
    "burned_naan":        "functional",
    "cracked_muffin":     "functional",
    "misshapen_cookie":   "cosmetic",
    "undersized_donut":   "cosmetic",
}

# Confidence reflects how reliable CV detection is for each class.
_CONFIDENCE: dict[str, float] = {
    "contaminated_bread": 0.97,
    "burned_naan":        0.93,
    "cracked_muffin":     0.91,
    "misshapen_cookie":   0.88,
    "undersized_donut":   0.85,
}


def triage_defect(
    defect_class: str,
    severity_hint: str,
    line: str,
    run_id: str,
) -> dict:
    """Return canonical triage result for a defect event.

    Args:
        defect_class: One of the 5 known defect classes.
        severity_hint: CV model's severity suggestion (advisory only).
        line: Production line identifier.
        run_id: Active run identifier.

    Returns:
        {severity, type, confidence, severity_overridden}
    """
    if defect_class not in _SEVERITY:
        return {
            "error": f"unknown defect_class: {defect_class}",
            "known_classes": list(_SEVERITY.keys()),
        }

    canonical_severity = _SEVERITY[defect_class]
    confidence = _CONFIDENCE[defect_class]
    severity_overridden = canonical_severity != severity_hint

    return {
        "severity": canonical_severity,
        "type": defect_class,
        "confidence": confidence,
        "severity_overridden": severity_overridden,
        "line": line,
        "run_id": run_id,
    }


# Anthropic tool spec — passed to run_agent / stream_agent as tool_specs
TRIAGE_DEFECT_SPEC: dict = {
    "name": "triage_defect",
    "description": (
        "Classify a food defect event into canonical severity and type. "
        "Returns severity (cosmetic/functional/food_safety), confidence score, "
        "and whether the CV model's hint was overridden."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "defect_class": {
                "type": "string",
                "description": "Defect class from the CV model.",
                "enum": list(_SEVERITY.keys()),
            },
            "severity_hint": {
                "type": "string",
                "description": "CV model's severity suggestion.",
                "enum": ["cosmetic", "functional", "food_safety"],
            },
            "line": {
                "type": "string",
                "description": "Production line identifier.",
            },
            "run_id": {
                "type": "string",
                "description": "Active production run identifier.",
            },
        },
        "required": ["defect_class", "severity_hint", "line", "run_id"],
    },
}
