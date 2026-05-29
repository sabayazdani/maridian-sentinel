"""Triage Agent — first stage in the defect-handling pipeline.

Responsibility: Classify an incoming defect event into a canonical severity level
(food_safety / functional / cosmetic) and defect type, overriding the CV model's
raw severity_hint with the plant's quality policy.

Inputs (from DefectEvent):
    defect_class    – CV model's defect label (e.g. "contamination", "shape_defect")
    severity_hint   – CV model's suggested severity (may be overridden)
    line            – Production line identifier
    run_id          – Batch identifier

Tool — triage_defect:
    Maps defect_class to a canonical {severity, type, confidence, requires_food_safety_review}.
    Confidence reflects how well-known the defect class is in the lookup table.
    The food-safety flag forces escalation downstream regardless of other scoring.

Output JSON:
    {
        "severity": "food_safety" | "functional" | "cosmetic",
        "type": str,
        "confidence": float,
        "requires_food_safety_review": bool
    }
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.triage import TRIAGE_DEFECT_SPEC, triage_defect

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "triage.md").read_text()

TOOL_SPECS = [TRIAGE_DEFECT_SPEC]
TOOL_HANDLERS = {"triage_defect": triage_defect}


def _messages(event: dict[str, Any]) -> list[dict[str, Any]]:
    description = event.get("problem_description", "")
    context = f"\n\nProblem context: {description}" if description else ""
    return [
        {
            "role": "user",
            "content": (
                f"Triage this defect event:\n\n"
                f"defect_class: {event['defect_class']}\n"
                f"severity_hint: {event['severity_hint']}\n"
                f"line: {event['line']}\n"
                f"run_id: {event['run_id']}\n"
                f"event_id: {event['event_id']}"
                f"{context}"
            ),
        }
    ]


async def run_triage(event: dict[str, Any]) -> dict[str, Any]:
    """Run triage agent and return parsed triage result."""
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event),
    )
    text = result.text.strip()
    if not text:
        raise ValueError(f"Triage agent returned no text after {result.rounds} rounds")

    # Strip markdown code fences if Claude wrapped the JSON
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        if text.startswith("json"):
            text = text[4:]

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Triage agent returned non-JSON: {text[:200]!r}") from exc


async def stream_triage(
    event: dict[str, Any],
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    """Stream triage agent events."""
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event),
        agent_name="triage",
        trace_id=trace_id,
    ):
        yield evt
