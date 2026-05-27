"""E3-T1 — triage_defect tool.

Deterministic classification: no DB, no external calls.
Maps defect_class + severity_hint to a canonical triage result.
"""

from __future__ import annotations

from typing import Literal

DefectClass = Literal[
    "crack",
    "burn_mark",
    "shape_variance",
    "size_out_of_spec",
    "contamination",
    "missing_topping",
    "underbaked",
]

DefectSeverity = Literal["cosmetic", "functional", "food_safety"]

# Ground-truth severity per defect class.
# severity_hint from the CV model is advisory; this table is authoritative.
_SEVERITY: dict[str, DefectSeverity] = {
    "contamination":   "food_safety",
    "underbaked":      "functional",
    "burn_mark":       "functional",
    "crack":           "functional",
    "shape_variance":  "cosmetic",
    "size_out_of_spec": "cosmetic",
    "missing_topping": "cosmetic",
}

# Confidence reflects how reliable CV detection is for each class.
_CONFIDENCE: dict[str, float] = {
    "contamination":   0.97,
    "burn_mark":       0.93,
    "crack":           0.91,
    "underbaked":      0.89,
    "shape_variance":  0.88,
    "missing_topping": 0.86,
    "size_out_of_spec": 0.85,
}


def triage_defect(
    defect_class: DefectClass,
    severity_hint: DefectSeverity,
    line: str,
    run_id: str,
) -> dict:
    """Return canonical triage result for a defect event.

    Args:
        defect_class: One of the 7 known defect classes.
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
                "description": "Defect type from the CV model.",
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
