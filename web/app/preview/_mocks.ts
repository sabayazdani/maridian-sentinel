import type { AgentDecision } from "@shared/contracts";

/**
 * Local-only fixtures so the DecisionCard can be reviewed across every
 * action variant before the real /agent/decide endpoint exists (E2-T3 / E3-T4).
 * Delete this file when the live SSE stream is wired in E5-T2.
 */
export const MOCK_DECISIONS: AgentDecision[] = [
  {
    event_id: "evt_3492",
    action: "accept_prime",
    reasoning:
      "Muffin passes every Loblaws prime check: dome height 28mm, no surface cracks, color score 7.2. No recovery action needed — ship as prime against batch BCH-2026-0526-03.",
    recovery_value_usd: 1.25,
    vs_discard_delta_usd: 1.25,
    confidence: 0.94,
    escalated: false,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      {
        tool: "spec_check",
        args: { customer: "loblaws", sku: "MUF-CHOC-6PK" },
        latency_ms: 42,
      },
      {
        tool: "batch_status",
        args: { batch_id: "BCH-2026-0526-03" },
        latency_ms: 18,
      },
    ],
  },
  {
    event_id: "evt_3491",
    action: "route_b_grade",
    reasoning:
      "Cracked muffin fails Loblaws cosmetic spec (top fracture > 4mm). B-grade outlet has a 200-unit slot today at $0.84/unit. Recovery beats discard by $1.34/unit.",
    recovery_value_usd: 0.84,
    vs_discard_delta_usd: 1.34,
    confidence: 0.87,
    escalated: false,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      {
        tool: "spec_check",
        args: { customer: "loblaws", sku: "MUF-CHOC-6PK" },
        latency_ms: 38,
      },
      {
        tool: "b_grade_demand",
        args: { sku: "MUF-CHOC-BULK" },
        latency_ms: 65,
      },
      {
        tool: "margin_calc",
        args: { unit_cost: 0.5, b_grade_price: 0.84 },
        latency_ms: 12,
      },
    ],
  },
  {
    event_id: "evt_3489",
    action: "repack",
    reasoning:
      "Misshapen cookie sits inside bulk-format tolerance. Repacking from a 12-count retail tray into a 200g bulk bag recovers $0.65/unit; 14 bulk bags are staged on Line 1.",
    recovery_value_usd: 0.65,
    vs_discard_delta_usd: 0.65,
    confidence: 0.79,
    escalated: false,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      { tool: "spec_check", args: { format: "bulk_200g" }, latency_ms: 31 },
      {
        tool: "inventory_check",
        args: { item: "bulk_bag_200g" },
        latency_ms: 22,
      },
      { tool: "margin_calc", args: { repack_cost: 0.08 }, latency_ms: 11 },
    ],
  },
  {
    event_id: "evt_3486",
    action: "escalate",
    reasoning:
      "Undersized donut sits at the boundary of cosmetic and functional defect classes. Confidence dropped to 0.58, below the 0.65 autonomy floor — routing to the floor supervisor for human judgement.",
    recovery_value_usd: 0,
    vs_discard_delta_usd: 0,
    confidence: 0.58,
    escalated: true,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      { tool: "spec_check", args: { sku: "DON-GLZ-12PK" }, latency_ms: 44 },
      {
        tool: "confidence_floor",
        args: { threshold: 0.65 },
        latency_ms: 4,
      },
    ],
  },
  {
    event_id: "evt_3478",
    action: "discard",
    reasoning:
      "Contaminated bread — food-safety class is non-recoverable per policy. No B-grade route exists. Marking the loss and raising a root-cause flag on Line 2 for QA follow-up.",
    recovery_value_usd: 0,
    vs_discard_delta_usd: -0.5,
    confidence: 0.96,
    escalated: false,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      {
        tool: "spec_check",
        args: { class: "contaminated_bread" },
        latency_ms: 28,
      },
      {
        tool: "policy_check",
        args: { policy: "food_safety_discard" },
        latency_ms: 8,
      },
    ],
  },
  {
    event_id: "evt_3501",
    action: "trigger_line_action",
    reasoning:
      "Third consecutive burned naan on Line 3 inside a 90-second window. Pattern is consistent with oven temperature drift — recommending an immediate line pause and recalibration before more units are lost.",
    recovery_value_usd: 0,
    vs_discard_delta_usd: 0,
    confidence: 0.91,
    escalated: false,
    agent_chain: ["triage", "options", "scorer", "decision"],
    tool_calls: [
      {
        tool: "defect_streak",
        args: { line: "L3", window_s: 90 },
        latency_ms: 12,
      },
      { tool: "line_state", args: { line: "L3" }, latency_ms: 19 },
      {
        tool: "trigger_pause",
        args: { line: "L3", reason: "burn_streak" },
        latency_ms: 7,
      },
    ],
  },
];
