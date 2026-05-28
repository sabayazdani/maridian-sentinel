"""E4-T6 — Orchestrator.

Chains Triage → Options → Scorer → Decision → Batch Tracker → (Recovery Planner on breach).
Yields StreamEvents for the SSE endpoint.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, AsyncGenerator

from agents.batch_tracker import stream_batch_tracker
from agents.decision import stream_decision
from agents.options import stream_options
from agents.recovery_planner import stream_recovery_planner
from agents.runtime import StreamEvent
from agents.scorer import stream_scorer
from agents.triage import stream_triage


# Stub outputs used when an agent returns unparseable text — keeps the stream
# alive for the demo rather than stopping on a JSON parse error.
_TRIAGE_STUB: dict[str, Any] = {
    "severity": "functional",
    "type": "unknown",
    "confidence": 0.5,
    "requires_food_safety_review": False,
}
_OPTIONS_STUB: list[Any] = [
    {"action": "warn", "rationale": "Options agent unavailable — defaulting to warn"}
]
_SCORED_STUB: list[Any] = [
    {"action": "warn", "recovery_value_usd": 0, "confidence": 0.5, "rationale": "Scorer unavailable"}
]


def _parse(text: str) -> Any:
    text = text.strip()
    # 1. Fenced code block at start of text
    if text.startswith("```"):
        parts = text.split("```")
        inner = parts[1] if len(parts) > 1 else text
        if inner.startswith("json"):
            inner = inner[4:]
        try:
            return json.loads(inner.strip())
        except json.JSONDecodeError:
            pass
    # 2. Fenced code block embedded in prose (```json ... ```)
    if "```" in text:
        for fence in ("```json", "```"):
            start = text.find(fence)
            if start != -1:
                inner = text[start + len(fence):]
                end = inner.find("```")
                inner = inner[:end] if end != -1 else inner
                try:
                    return json.loads(inner.strip())
                except json.JSONDecodeError:
                    pass
    # 3. Bare JSON — try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # 4. JSON array or object embedded in prose
    for start_char, end_char in [("[", "]"), ("{", "}")]:
        s = text.find(start_char)
        if s != -1:
            e = text.rfind(end_char)
            if e > s:
                try:
                    return json.loads(text[s : e + 1])
                except json.JSONDecodeError:
                    pass
    raise json.JSONDecodeError("no JSON found", text, 0)


_COLLECT_TIMEOUT = 45.0  # seconds per agent stage before treating as hung


async def _collect(
    gen: AsyncGenerator[StreamEvent, None],
    agent_name: str,
) -> tuple[list[StreamEvent], str]:
    """Drain a stream agent generator, return (events, last_thinking_text)."""
    events: list[StreamEvent] = []
    last_thinking = ""
    async for evt in gen:
        if evt.type != "done":
            events.append(evt)
        if evt.type == "agent_thinking":
            last_thinking = evt.data.get("text", "")
    return events, last_thinking


async def _collect_safe(
    gen: AsyncGenerator[StreamEvent, None],
    agent_name: str,
) -> tuple[list[StreamEvent], str]:
    """Like _collect but gives up after _COLLECT_TIMEOUT seconds.

    Prevents rate-limit retry sleeps or hung API calls from stalling the
    entire orchestrator indefinitely. Returns empty events + empty thinking
    on timeout so the orchestrator can fall back to its stubs and continue.
    """
    try:
        return await asyncio.wait_for(
            _collect(gen, agent_name),
            timeout=_COLLECT_TIMEOUT,
        )
    except asyncio.TimeoutError:
        return (
            [StreamEvent("error", {"message": f"{agent_name} timed out after {_COLLECT_TIMEOUT}s", "degraded": True})],
            "",
        )


async def stream_orchestrator(
    event: dict[str, Any],
    trace_id: str = "",
) -> AsyncGenerator[StreamEvent, None]:
    if not trace_id:
        trace_id = uuid.uuid4().hex[:8]

    # ── Triage ────────────────────────────────────────────────────────────────
    events, last_thinking = await _collect_safe(stream_triage(event, trace_id=trace_id), "triage")
    for evt in events:
        yield evt

    if not last_thinking:
        yield StreamEvent("error", {"message": "Triage agent produced no output", "degraded": True})
        triage = _TRIAGE_STUB
    else:
        try:
            triage = _parse(last_thinking)
        except Exception as exc:
            yield StreamEvent("error", {"message": f"Triage parse error: {exc}", "degraded": True})
            triage = _TRIAGE_STUB

    # ── Options ───────────────────────────────────────────────────────────────
    events, last_thinking = await _collect_safe(stream_options(event, triage, trace_id=trace_id), "options")
    for evt in events:
        yield evt

    if not last_thinking:
        yield StreamEvent("error", {"message": "Options agent produced no output", "degraded": True})
        options = _OPTIONS_STUB
    else:
        try:
            options = _parse(last_thinking)
        except Exception as exc:
            yield StreamEvent("error", {"message": f"Options parse error: {exc}", "degraded": True})
            options = _OPTIONS_STUB

    # ── Scorer ────────────────────────────────────────────────────────────────
    events, last_thinking = await _collect_safe(
        stream_scorer(event, triage, options, units_affected=1, trace_id=trace_id), "scorer"
    )
    for evt in events:
        yield evt

    if not last_thinking:
        yield StreamEvent("error", {"message": "Scorer agent produced no output", "degraded": True})
        scored = _SCORED_STUB
    else:
        try:
            scored = _parse(last_thinking)
        except Exception as exc:
            yield StreamEvent("error", {"message": f"Scorer parse error: {exc}", "degraded": True})
            scored = _SCORED_STUB

    # ── Decision ──────────────────────────────────────────────────────────────
    events, last_thinking = await _collect_safe(
        stream_decision(event, triage, scored, trace_id=trace_id), "decision"
    )
    for evt in events:
        yield evt

    decision: dict[str, Any] | None = None
    if last_thinking:
        try:
            decision = _parse(last_thinking)
        except Exception:
            pass

    if decision:
        yield StreamEvent("decision_made", decision)

    # ── Batch Tracker ─────────────────────────────────────────────────────────
    batch_id = event.get("run_id", "")
    if not batch_id:
        yield StreamEvent("done", {"trace_id": trace_id})
        return

    events, last_thinking = await _collect_safe(
        stream_batch_tracker(batch_id, trace_id=trace_id), "batch_tracker"
    )
    for evt in events:
        yield evt

    batch_ledger: dict[str, Any] | None = None
    if last_thinking:
        try:
            batch_ledger = _parse(last_thinking)
        except Exception:
            pass

    if batch_ledger:
        yield StreamEvent("batch_updated", batch_ledger)

    # ── Recovery Planner (only on SLA breach) ────────────────────────────────
    if batch_ledger and batch_ledger.get("breached"):
        events, last_thinking = await _collect_safe(
            stream_recovery_planner(batch_ledger, trace_id=trace_id), "recovery_planner"
        )
        for evt in events:
            yield evt

        if last_thinking:
            try:
                recovery = _parse(last_thinking)
                if recovery.get("proposals"):
                    yield StreamEvent("recovery_proposed", recovery["proposals"])
                if recovery.get("customer_draft"):
                    yield StreamEvent("draft_ready", recovery["customer_draft"])
            except Exception:
                pass

    yield StreamEvent("done", {"trace_id": trace_id})
