"""Recovery Planner Agent — sixth (conditional) stage in the defect-handling pipeline.

Triggered only when the Batch Tracker reports an SLA breach. Proposes 1–3
concrete recovery actions for the Line Lead to choose from, and drafts a
customer-facing fulfillment status update for the Account Manager to review
before sending. The agent never sends the message autonomously.

Recovery types:
    extend       – Schedule additional production time to recover the shortfall
    substitute   – Fulfill with an alternate approved SKU
    partial_ship – Ship available prime units and notify customer of shortfall
                   (always included as the guaranteed fallback option)

Input:
    batch_ledger – BatchLedgerEntry from the Batch Tracker Agent (including shortfall)

Tool — propose_recovery_action:
    Generates ranked recovery options based on raw material availability,
    scheduled capacity, and substitute SKU mappings. Returns options with
    cost estimates and feasibility flags.

Output JSON:
    {
        "proposals": [
            {
                "type": "extend" | "substitute" | "partial_ship",
                "units": int,
                "estimated_time_min": int,
                "raw_material_ok": bool,
                "cost_estimate_usd": float,
                "recommended": bool,
                "rationale": str
            }
        ],
        "customer_draft": {
            "customer": str,
            "batch_id": str,
            "subject": str,
            "body": str,
            "tone": str,
            "ready_to_send": false
        }
    }
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, AsyncGenerator

from agents.runtime import AgentResult, StreamEvent, run_agent, stream_agent
from tools.recovery_action import PROPOSE_RECOVERY_ACTION_SPEC, propose_recovery_action

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "recovery_planner.md").read_text()

TOOL_SPECS = [PROPOSE_RECOVERY_ACTION_SPEC]
TOOL_HANDLERS = {"propose_recovery_action": propose_recovery_action}


def _messages(batch_ledger: dict[str, Any]) -> list[dict[str, Any]]:
    shortfall = batch_ledger.get("target_units", 0) - batch_ledger.get("produced_prime", 0)
    return [
        {
            "role": "user",
            "content": (
                f"This batch has breached its SLA. Propose recovery actions and draft a customer update.\n\n"
                f"Batch ledger:\n"
                f"  batch_id: {batch_ledger.get('batch_id')}\n"
                f"  customer: {batch_ledger.get('customer')}\n"
                f"  sku: {batch_ledger.get('sku')}\n"
                f"  target_units: {batch_ledger.get('target_units')}\n"
                f"  produced_prime: {batch_ledger.get('produced_prime')}\n"
                f"  discarded: {batch_ledger.get('discarded')}\n"
                f"  fulfillment_pct: {batch_ledger.get('fulfillment_pct'):.1f}%\n"
                f"  sla_threshold: {batch_ledger.get('sla_threshold'):.1%}\n"
                f"  shortfall: {shortfall} units"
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


async def run_recovery_planner(batch_ledger: dict[str, Any]) -> dict[str, Any]:
    result: AgentResult = await run_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(batch_ledger),
    )
    if not result.text:
        raise ValueError(f"Recovery Planner returned no text after {result.rounds} rounds")
    try:
        return _parse(result.text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Recovery Planner returned non-JSON: {result.text[:200]!r}") from exc


async def stream_recovery_planner(
    batch_ledger: dict[str, Any],
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    async for evt in stream_agent(
        system_prompt=SYSTEM_PROMPT,
        tool_specs=TOOL_SPECS,
        tool_handlers=TOOL_HANDLERS,
        messages=_messages(batch_ledger),
        agent_name="recovery_planner",
        trace_id=trace_id,
    ):
        yield evt
