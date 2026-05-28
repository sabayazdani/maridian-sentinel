"""Agent runtime — generic Claude tool-use harness for FGF Sentinel.

All specialist agents (Triage, Options, Scorer, Decision, etc.) call into
run_agent() or stream_agent(). Neither function knows which agent is running —
that's the caller's responsibility via system_prompt + tool_specs.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Callable

import anthropic
from dotenv import load_dotenv

load_dotenv()

# Server-side tool log (E1-T6). One line per tool call — {tool, args, latency_ms}
# — captured in Railway's log stream for ops debugging during rehearsal/demo.
_tool_log = logging.getLogger("sentinel.tools")

MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 4096
MAX_ROUNDS = 8
_RETRY_DELAYS = [15, 30, 60]  # seconds to wait on successive 429s
AGENT_TIMEOUT = 30.0  # seconds per Claude API call — prevents demo hangs

_client_instance: anthropic.AsyncAnthropic | None = None


def _client() -> anthropic.AsyncAnthropic:
    global _client_instance
    if _client_instance is None:
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        _client_instance = anthropic.AsyncAnthropic(api_key=key)
    return _client_instance


# ---------------------------------------------------------------------------
# Public data types
# ---------------------------------------------------------------------------


@dataclass
class ToolCallRecord:
    tool: str
    args: dict[str, Any]
    result: dict[str, Any] | None = None
    latency_ms: int | None = None


@dataclass
class AgentResult:
    text: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    rounds: int = 0


@dataclass
class StreamEvent:
    """One event emitted by stream_agent. The SSE layer serialises these."""
    # type values: agent_thinking | tool_call_start | tool_call_result | done | error
    type: str
    data: dict[str, Any]


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------


async def _execute_tool(
    block: Any,
    tool_handlers: dict[str, Callable[..., Any]],
) -> tuple[ToolCallRecord, dict[str, Any]]:
    """Run one tool_use block. Returns (record, tool_result_message)."""
    record = ToolCallRecord(tool=block.name, args=block.input)
    t0 = time.monotonic()

    handler = tool_handlers.get(block.name)
    if handler is None:
        result: dict[str, Any] = {"error": f"unknown tool: {block.name}"}
    else:
        result = {"error": "not executed"}
        for attempt in range(2):  # retry-once on transient failure
            try:
                raw = handler(**block.input)
                if asyncio.iscoroutine(raw):
                    raw = await raw
                result = raw if isinstance(raw, dict) else {"result": raw}
                break
            except Exception as exc:
                if attempt == 0:
                    await asyncio.sleep(0.3)
                else:
                    result = {"error": str(exc)}

    record.result = result
    record.latency_ms = int((time.monotonic() - t0) * 1000)

    # E1-T6: structured server-side log per tool call. Args only (not the full
    # result payload — too noisy); failed calls logged at WARNING so they're
    # easy to spot in Railway logs.
    if isinstance(result, dict) and "error" in result:
        _tool_log.warning(
            "tool=%s args=%s latency_ms=%s error=%s",
            block.name, block.input, record.latency_ms, result["error"],
        )
    else:
        _tool_log.info(
            "tool=%s args=%s latency_ms=%s",
            block.name, block.input, record.latency_ms,
        )

    tool_result_msg = {
        "type": "tool_result",
        "tool_use_id": block.id,
        "content": json.dumps(result),
    }
    return record, tool_result_msg


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run_agent(
    system_prompt: str,
    tool_specs: list[dict[str, Any]],
    tool_handlers: dict[str, Callable[..., Any]],
    messages: list[dict[str, Any]],
    max_rounds: int = MAX_ROUNDS,
) -> AgentResult:
    """Run a Claude agent with tool use.

    Loops up to max_rounds, executing tool calls until Claude stops or the
    limit is hit. Returns final assistant text + full tool-call trace.
    """
    client = _client()
    msgs = list(messages)
    tool_calls: list[ToolCallRecord] = []
    response = None

    for round_num in range(max_rounds):
        kwargs: dict[str, Any] = dict(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=msgs,
        )
        if tool_specs:
            kwargs["tools"] = tool_specs

        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            if delay:
                await asyncio.sleep(delay)
            try:
                response = await asyncio.wait_for(
                    client.messages.create(**kwargs),
                    timeout=AGENT_TIMEOUT,
                )
                break
            except asyncio.TimeoutError:
                raise RuntimeError(f"Agent call timed out after {AGENT_TIMEOUT}s")
            except anthropic.RateLimitError:
                if attempt == len(_RETRY_DELAYS):
                    raise
        msgs.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            text = " ".join(b.text for b in response.content if hasattr(b, "text"))
            return AgentResult(text=text, tool_calls=tool_calls, rounds=round_num + 1)

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            record, tool_result_msg = await _execute_tool(block, tool_handlers)
            tool_calls.append(record)
            tool_results.append(tool_result_msg)

        msgs.append({"role": "user", "content": tool_results})

    # Exhausted rounds — return whatever text the last response had
    text = ""
    if response is not None:
        text = " ".join(b.text for b in response.content if hasattr(b, "text"))
    return AgentResult(text=text, tool_calls=tool_calls, rounds=max_rounds)


async def stream_agent(
    system_prompt: str,
    tool_specs: list[dict[str, Any]],
    tool_handlers: dict[str, Callable[..., Any]],
    messages: list[dict[str, Any]],
    agent_name: str = "agent",
    trace_id: str = "",
    max_rounds: int = MAX_ROUNDS,
) -> AsyncGenerator[StreamEvent, None]:
    """Stream agent events as they happen.

    Yields StreamEvent objects for: agent_thinking, tool_call_start,
    tool_call_result, done, error. The SSE endpoint consumes this generator.
    """
    try:
        client = _client()
    except RuntimeError as exc:
        yield StreamEvent(type="error", data={"message": str(exc)})
        return

    msgs = list(messages)
    total_tool_calls = 0

    for round_num in range(max_rounds):
        kwargs: dict[str, Any] = dict(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=msgs,
        )
        if tool_specs:
            kwargs["tools"] = tool_specs

        response = None
        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            if delay:
                await asyncio.sleep(delay)
            try:
                response = await asyncio.wait_for(
                    client.messages.create(**kwargs),
                    timeout=AGENT_TIMEOUT,
                )
                break
            except asyncio.TimeoutError:
                yield StreamEvent(type="error", data={"message": f"Agent call timed out after {AGENT_TIMEOUT}s"})
                return
            except anthropic.RateLimitError:
                if attempt == len(_RETRY_DELAYS):
                    yield StreamEvent(type="error", data={"message": "Rate limit: retries exhausted"})
                    return
            except Exception as exc:
                yield StreamEvent(type="error", data={"message": str(exc)})
                return

        for block in response.content:
            if hasattr(block, "text") and block.text:
                yield StreamEvent(type="agent_thinking", data={"agent": agent_name, "text": block.text})

        msgs.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            yield StreamEvent(type="done", data={"trace_id": trace_id})
            return

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            yield StreamEvent(
                type="tool_call_start",
                data={"tool": block.name, "args": block.input},
            )

            record, tool_result_msg = await _execute_tool(block, tool_handlers)
            total_tool_calls += 1

            yield StreamEvent(
                type="tool_call_result",
                data={
                    "tool": block.name,
                    "result": record.result,
                    "latency_ms": record.latency_ms,
                },
            )

            tool_results.append(tool_result_msg)

        msgs.append({"role": "user", "content": tool_results})

    yield StreamEvent(type="done", data={"trace_id": trace_id})
