"""E4-T5 — Decision Agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.log_decision import LOG_DECISION_SPEC, log_decision
from tools.recent_defects import QUERY_RECENT_DEFECTS_SPEC, query_recent_defects

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "decision.md").read_text()

TOOL_SPECS = [QUERY_RECENT_DEFECTS_SPEC, LOG_DECISION_SPEC]
TOOL_HANDLERS = {
    "query_recent_defects": query_recent_defects,
    "log_decision": log_decision,
}


def _messages(
    event: dict[str, Any],
    triage: dict[str, Any],
    scored_options: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    scored_text = "\n".join(
        f"  {i+1}. {o['action']} — score ${o.get('score', 0):.2f}, "
        f"recovery ${o.get('total_recovery', 0):.2f}: {o.get('justification', '')}"
        for i, o in enumerate(scored_options)
    )
    return [
        {
            "role": "user",
            "content": (
                f"Make the final decision for this defect event.\n\n"
                f"Triage:\n"
                f"  severity: {triage['severity']}\n"
                f"  type: {triage['type']}\n"
                f"  confidence: {triage['confidence']}\n"
                f"  requires_food_safety_review: {triage['requires_food_safety_review']}\n\n"
                f"Event:\n"
                f"  event_id: {event['event_id']}\n"
                f"  batch_id: {event.get('run_id', '')}\n"
                f"  line: {event['line']}\n"
                f"  defect_type: {event['defect_class']}\n\n"
                f"Scored options (best first):\n{scored_text}"
            ),
        }
    ]


def _parse(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


async def run_decision(
    event: dict[str, Any],
    triage: dict[str, Any],
    scored_options: list[dict[str, Any]],
) -> dict[str, Any]:
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage, scored_options),
    )
    if not result.text:
        raise ValueError(f"Decision agent returned no text after {result.rounds} rounds")
    try:
        return _parse(result.text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Decision agent returned non-JSON: {result.text[:200]!r}") from exc


async def stream_decision(
    event: dict[str, Any],
    triage: dict[str, Any],
    scored_options: list[dict[str, Any]],
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(event, triage, scored_options),
        agent_name="decision",
        trace_id=trace_id,
    ):
        yield evt
