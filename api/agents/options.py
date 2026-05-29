"""Options Agent — second stage in the defect-handling pipeline.

Responsibility: Given a triage result, determine the set of viable recovery
actions for the defective unit(s). Consults production line state, customer
quality requirements, repackaging routes, and B-grade buyer demand.

Inputs:
    event   – DefectEvent (line, defect_class, event_id, timestamp)
    triage  – Output of the Triage Agent {severity, type, requires_food_safety_review}

Tools:
    lookup_run_context    – Production line state (SKU, target qty, current status)
    lookup_customer_spec  – Customer's quality constraints and SLA thresholds
    query_repack_paths    – Available repackaging routes for this SKU and defect type
    check_b_grade_demand  – Whether B-grade buyers exist for this SKU right now

Output JSON: list of option objects, each with:
    {
        "action": "continue" | "warn" | "repack" | "route_b_grade" | "extend_run" | "escalate" | "scrap",
        "rationale": str
    }
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.b_grade_demand import CHECK_B_GRADE_DEMAND_SPEC, check_b_grade_demand
from tools.customer_spec import LOOKUP_CUSTOMER_SPEC_SPEC, lookup_customer_spec
from tools.repack_paths import QUERY_REPACK_PATHS_SPEC, query_repack_paths
from tools.run_context import LOOKUP_RUN_CONTEXT_SPEC, lookup_run_context

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "options.md").read_text()

TOOL_SPECS = [
    LOOKUP_RUN_CONTEXT_SPEC,
    LOOKUP_CUSTOMER_SPEC_SPEC,
    QUERY_REPACK_PATHS_SPEC,
    CHECK_B_GRADE_DEMAND_SPEC,
]
TOOL_HANDLERS = {
    "lookup_run_context": lookup_run_context,
    "lookup_customer_spec": lookup_customer_spec,
    "query_repack_paths": query_repack_paths,
    "check_b_grade_demand": check_b_grade_demand,
}


def _messages(event: dict[str, Any], triage: dict[str, Any]) -> list[dict[str, Any]]:
    description = event.get("problem_description", "")
    context = f"\n\nProblem context: {description}" if description else ""
    return [
        {
            "role": "user",
            "content": (
                f"Determine viable options for this defect event.\n\n"
                f"Triage result:\n"
                f"  severity: {triage['severity']}\n"
                f"  type: {triage['type']}\n"
                f"  requires_food_safety_review: {triage['requires_food_safety_review']}\n\n"
                f"Defect event:\n"
                f"  line: {event['line']}\n"
                f"  timestamp: {event['timestamp']}\n"
                f"  defect_class: {event['defect_class']}\n"
                f"  event_id: {event['event_id']}"
                f"{context}"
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


async def run_options(event: dict[str, Any], triage: dict[str, Any]) -> list[dict[str, Any]]:
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage),
    )
    if not result.text:
        raise ValueError(f"Options agent returned no text after {result.rounds} rounds")
    try:
        return _parse(result.text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Options agent returned non-JSON: {result.text[:200]!r}") from exc


async def stream_options(
    event: dict[str, Any],
    triage: dict[str, Any],
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage),
        agent_name="options",
        trace_id=trace_id,
    ):
        yield evt
