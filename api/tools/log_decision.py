"""E3-T12 — log_decision tool.

Writes a decision record to decision_log. Captures the full agent chain
by serializing it into the reasoning field (schema has no agent_chain column).
Returns the new decision_id so callers can reference it.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from db.connection import get_db_conn

_VALID_ACTIONS = frozenset(
    ["accept_prime", "warn", "repack", "route_b_grade", "extend_run", "escalate", "scrap"]
)


def log_decision(
    batch_id: str,
    action: str,
    reasoning: str,
    agent_chain: list,
    event_id: str = "",
) -> dict:
    """Write an agent decision to the decision_log table.

    Args:
        batch_id: Batch/run ID (FK → batches.batch_id).
        action: Recommended action (one of the 7 DecisionAction values).
        reasoning: Plain-language explanation for QA review.
        agent_chain: List of agent names in the call chain (e.g. ['triage', 'options']).
        event_id: Original defect event ID for cross-reference (optional).

    Returns:
        {decision_id, batch_id, action, status, created_at}
        or {error: ...} if the batch_id is not found.
    """
    if action not in _VALID_ACTIONS:
        return {
            "error": f"invalid action '{action}'",
            "valid_actions": sorted(_VALID_ACTIONS),
        }

    # Enrich reasoning with agent chain + event reference
    chain_note = f"\n\n[agent_chain: {', '.join(agent_chain)}]"
    if event_id:
        chain_note += f"  [event_id: {event_id}]"
    full_reasoning = reasoning + chain_note

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    with get_db_conn() as conn:
        # Verify batch exists
        exists = conn.execute(
            "SELECT 1 FROM batches WHERE batch_id = ?", (batch_id,)
        ).fetchone()
        if exists is None:
            return {"error": f"batch not found: {batch_id}"}

        cur = conn.execute(
            """
            INSERT INTO decision_log (batch_id, recommended_action, reasoning, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (batch_id, action, full_reasoning, created_at),
        )
        decision_id = cur.lastrowid

    return {
        "decision_id": decision_id,
        "batch_id": batch_id,
        "action": action,
        "status": "pending",
        "created_at": created_at,
    }


LOG_DECISION_SPEC: dict = {
    "name": "log_decision",
    "description": (
        "Write an agent decision to the audit log. "
        "Call this as the final step after deciding an action. "
        "Returns the decision_id for the new record."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "batch_id": {
                "type": "string",
                "description": "Batch/run ID, e.g. 'BATCH-001'.",
            },
            "action": {
                "type": "string",
                "description": "Recommended action.",
                "enum": ["accept_prime", "warn", "repack", "route_b_grade", "extend_run", "escalate", "scrap"],
            },
            "reasoning": {
                "type": "string",
                "description": "Plain-language explanation for QA review.",
            },
            "agent_chain": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Ordered list of agent names that contributed to this decision.",
            },
            "event_id": {
                "type": "string",
                "description": "Original defect event ID for cross-reference (optional).",
            },
        },
        "required": ["batch_id", "action", "reasoning", "agent_chain"],
    },
}
