# API Contracts (E1-T4)

Source of truth for shapes exchanged between `/web` and `/api`. TypeScript lives in [`./contracts.ts`](./contracts.ts), Python in [`../api/contracts.py`](../api/contracts.py). **They must match field-for-field.** When you change one, change both in the same PR.

See BACKLOG.md E1-T4 for the AC.

## Contracts in this file

- `DefectEvent` — emitted by the CV mock; consumed by the orchestrator
- `ToolCall` — single tool invocation in the agent chain (start + result)
- `AgentDecision` — final decision from the Decision agent
- `BatchLedgerEntry` — running fulfillment state for a batch
- `RecoveryProposal` — Line Lead recovery option from Recovery Planner
- `CustomerFulfillmentDraft` — drafted customer status update (never auto-sent)

## SSE event shapes (E4-T9)

Events streamed from `/agent/process-defect/stream`:

| `event` | `data` shape |
|---|---|
| `tool_call_start` | `{ tool: string, args: object }` |
| `tool_call_result` | `{ tool: string, result: object, latency_ms: number }` |
| `agent_thinking` | `{ agent: string, text: string }` |
| `decision_made` | `AgentDecision` |
| `batch_updated` | `BatchLedgerEntry` |
| `recovery_proposed` | `RecoveryProposal[]` |
| `draft_ready` | `CustomerFulfillmentDraft` |
| `done` | `{ trace_id: string }` |
