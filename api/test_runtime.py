"""Quick smoke test for agents/runtime.py. Run from /api with the venv active.

    python test_runtime.py
"""

import asyncio
from datetime import datetime

from agents.runtime import run_agent, stream_agent

# A trivial tool so we don't need the DB
def get_current_time() -> dict:
    return {"time": datetime.now().isoformat()}

TOOL_SPEC = {
    "name": "get_current_time",
    "description": "Returns the current server time as an ISO 8601 string.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}

SYSTEM = "You are a test agent. When asked for the time, call get_current_time."
MESSAGES = [{"role": "user", "content": "What time is it right now?"}]


async def test_run_agent() -> None:
    print("\n=== run_agent ===")
    result = await run_agent(
        system_prompt=SYSTEM,
        tool_specs=[TOOL_SPEC],
        tool_handlers={"get_current_time": get_current_time},
        messages=MESSAGES,
    )
    print(f"text    : {result.text}")
    print(f"rounds  : {result.rounds}")
    print(f"tools   : {len(result.tool_calls)}")
    for tc in result.tool_calls:
        print(f"  {tc.tool}({tc.args}) -> {tc.result}  [{tc.latency_ms}ms]")


async def test_stream_agent() -> None:
    print("\n=== stream_agent ===")
    async for event in stream_agent(
        system_prompt=SYSTEM,
        tool_specs=[TOOL_SPEC],
        tool_handlers={"get_current_time": get_current_time},
        messages=MESSAGES,
        agent_name="test_agent",
        trace_id="smoke-test-001",
    ):
        print(f"[{event.type}]  {event.data}")


async def main() -> None:
    await test_run_agent()
    await test_stream_agent()


asyncio.run(main())
