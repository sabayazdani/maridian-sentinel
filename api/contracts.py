"""E1-T4 — API contract (Python side). Mirror /shared/contracts.ts.

Change one, change both in the same PR.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DefectSeverity = Literal["cosmetic", "functional", "food_safety"]

DefectClass = Literal[
    "crack",
    "burn_mark",
    "shape_variance",
    "size_out_of_spec",
    "contamination",
    "missing_topping",
    "underbaked",
]

DecisionAction = Literal[
    "continue",
    "warn",
    "repack",
    "route_b_grade",
    "extend_run",
    "escalate",
    "scrap",
]


class DefectEvent(BaseModel):
    event_id: str
    image_url: str
    defect_class: DefectClass
    severity_hint: DefectSeverity
    line: str
    run_id: str
    timestamp: str  # ISO 8601


class ToolCall(BaseModel):
    tool: str
    args: dict[str, Any]
    result: dict[str, Any] | None = None
    latency_ms: int | None = None


class AgentDecision(BaseModel):
    event_id: str
    action: DecisionAction
    reasoning: str
    recovery_value_usd: float
    vs_discard_delta_usd: float
    confidence: float = Field(ge=0.0, le=1.0)
    escalated: bool
    agent_chain: list[str]
    tool_calls: list[ToolCall]


class BatchLedgerEntry(BaseModel):
    batch_id: str
    customer: str
    sku: str
    target_units: int
    produced_prime: int
    produced_b_grade: int
    discarded: int
    fulfillment_pct: float
    sla_threshold: float
    breached: bool


class RecoveryProposal(BaseModel):
    type: Literal["extend", "substitute", "partial_ship"]
    units: int
    estimated_time_min: int
    raw_material_ok: bool
    cost_estimate_usd: float
    recommended: bool
    rationale: str


class CustomerFulfillmentDraft(BaseModel):
    customer: str
    batch_id: str
    subject: str
    body: str
    tone: Literal["matter_of_fact"] = "matter_of_fact"
    ready_to_send: Literal[False] = False  # invariant — never auto-sent
    created_at: str
