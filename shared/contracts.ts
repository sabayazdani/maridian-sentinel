// E1-T4 — API contract (TypeScript side). Mirror in /api/contracts.py.
// Change one, change both in the same PR.

export type DefectSeverity = "cosmetic" | "functional" | "food_safety";

export type DefectClass =
  | "crack"
  | "burn_mark"
  | "shape_variance"
  | "size_out_of_spec"
  | "contamination"
  | "missing_topping"
  | "underbaked";

export type DecisionAction =
  | "continue"
  | "warn"
  | "repack"
  | "route_b_grade"
  | "extend_run"
  | "escalate"
  | "scrap";

export interface DefectEvent {
  event_id: string;
  image_url: string;
  defect_class: DefectClass;
  severity_hint: DefectSeverity;
  line: string;
  run_id: string;
  timestamp: string; // ISO 8601
}

export interface ToolCall {
  tool: string;
  args: Record<string, unknown>;
  result?: Record<string, unknown>;
  latency_ms?: number;
}

export interface AgentDecision {
  event_id: string;
  action: DecisionAction;
  reasoning: string;
  recovery_value_usd: number;
  vs_discard_delta_usd: number;
  confidence: number; // 0..1
  escalated: boolean;
  agent_chain: string[]; // ["triage", "options", "scorer", "decision"]
  tool_calls: ToolCall[];
}

export interface BatchLedgerEntry {
  batch_id: string;
  customer: string;
  sku: string;
  target_units: number;
  produced_prime: number;
  produced_b_grade: number;
  discarded: number;
  fulfillment_pct: number;
  sla_threshold: number;
  breached: boolean;
}

export interface RecoveryProposal {
  type: "extend" | "substitute" | "partial_ship";
  units: number;
  estimated_time_min: number;
  raw_material_ok: boolean;
  cost_estimate_usd: number;
  recommended: boolean;
  rationale: string;
}

export interface CustomerFulfillmentDraft {
  customer: string;
  batch_id: string;
  subject: string;
  body: string;
  tone: "matter_of_fact";
  ready_to_send: false; // never true — always pending account manager
  created_at: string;
}
