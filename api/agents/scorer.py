"""Scorer Agent — third stage in the defect-handling pipeline.

Responsibility: Score and rank each viable option from the Options Agent by
recovery value (dollars saved vs. discarding the affected units). Considers
inventory availability, B-grade pricing, and repack costs.

Inputs:
    event          – DefectEvent (SKU, line)
    triage         – Triage result {severity, confidence}
    options        – List of viable options from the Options Agent
    units_affected – Number of units flagged by this defect event

Tools:
    lookup_inventory         – Current finished stock, raw material capacity, next scheduled run
    calculate_recovery_value – Pure-math: recovery $ vs. discard $ for a given action
    check_b_grade_demand     – B-grade price per unit and available buyer demand

Output JSON: ranked list (best first) of scored options, each with:
    {
        "action": str,
        "recovery_value_usd": float,
        "vs_discard_delta_usd": float,
        "confidence": float,
        "justification": str
    }
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.b_grade_demand import CHECK_B_GRADE_DEMAND_SPEC, check_b_grade_demand
from tools.inventory import LOOKUP_INVENTORY_SPEC, lookup_inventory
from tools.recovery_value import CALCULATE_RECOVERY_VALUE_SPEC, calculate_recovery_value

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "scorer.md").read_text()

TOOL_SPECS = [LOOKUP_INVENTORY_SPEC, CALCULATE_RECOVERY_VALUE_SPEC, CHECK_B_GRADE_DEMAND_SPEC]
TOOL_HANDLERS = {
    "lookup_inventory": lookup_inventory,
    "calculate_recovery_value": calculate_recovery_value,
    "check_b_grade_demand": check_b_grade_demand,
}


def _messages(
    event: dict[str, Any],
    triage: dict[str, Any],
    options: list[dict[str, Any]],
    units_affected: int,
) -> list[dict[str, Any]]:
    options_text = "\n".join(f"  - {o['action']}: {o['rationale']}" for o in options)
    return [
        {
            "role": "user",
            "content": (
                f"Score and rank these viable options.\n\n"
                f"Triage: severity={triage['severity']}, confidence={triage['confidence']}\n"
                f"SKU: {event.get('sku', 'SKU-001')}\n"
                f"Units affected: {units_affected}\n\n"
                f"Viable options:\n{options_text}"
            ),
        }
    ]


def _parse(text: str) -> list[dict[str, Any]]:
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


async def run_scorer(
    event: dict[str, Any],
    triage: dict[str, Any],
    options: list[dict[str, Any]],
    units_affected: int = 1,
) -> list[dict[str, Any]]:
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage, options, units_affected),
    )
    if not result.text:
        raise ValueError(f"Scorer agent returned no text after {result.rounds} rounds")
    try:
        return _parse(result.text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Scorer agent returned non-JSON: {result.text[:200]!r}") from exc


async def stream_scorer(
    event: dict[str, Any],
    triage: dict[str, Any],
    options: list[dict[str, Any]],
    units_affected: int = 1,
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage, options, units_affected),
        agent_name="scorer",
        trace_id=trace_id,
    ):
        yield evt
