"""E4-T7 — Batch Tracker Agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.batch_fulfillment import TRACK_BATCH_FULFILLMENT_SPEC, track_batch_fulfillment

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "batch_tracker.md").read_text()

TOOL_SPECS = [TRACK_BATCH_FULFILLMENT_SPEC]
TOOL_HANDLERS = {"track_batch_fulfillment": track_batch_fulfillment}


def _messages(batch_id: str) -> list[dict[str, Any]]:
    return [
        {
            "role": "user",
            "content": f"Update and return the fulfillment ledger for batch: {batch_id}",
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


async def run_batch_tracker(batch_id: str) -> dict[str, Any]:
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(batch_id),
    )
    if not result.text:
        raise ValueError(f"Batch Tracker returned no text after {result.rounds} rounds")
    try:
        return _parse(result.text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Batch Tracker returned non-JSON: {result.text[:200]!r}") from exc


async def stream_batch_tracker(
    batch_id: str,
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(batch_id),
        agent_name="batch_tracker",
        trace_id=trace_id,
    ):
        yield evt
