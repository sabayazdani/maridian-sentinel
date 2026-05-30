# FGF Sentinel — TMLS Agentic AI Hackathon 2026

## What Are AI Agents?

An AI agent is a program that uses a large language model (LLM) as its reasoning engine, but goes beyond simple question-answering. Instead of generating a single response, an agent can **take actions**: it calls tools, reads data, writes to databases, and decides what to do next based on what it learns. Most importantly, it does this in a loop — observing results, reasoning about them, and choosing the next step — until the task is done.

The key properties that distinguish an agent from a plain LLM call:

- **Tool use** — the model can invoke real functions (database queries, calculations, API calls) mid-reasoning
- **Multi-step loops** — the model keeps going until it has enough information to give a confident answer
- **Structured outputs** — results are machine-readable JSON, not free-form prose, so downstream systems can act on them
- **Autonomy with guardrails** — agents make decisions independently but escalate to humans when uncertainty or risk is too high

In a multi-agent system, specialized agents are chained: each one solves a narrow sub-problem, passes its result to the next, and the orchestrator coordinates the whole pipeline.

---

## The Problem We Are Solving

FGF Brands is a high-volume food manufacturer. On any given day, computer vision (CV) cameras on the production line are flagging hundreds of defects per batch — underfilled packages, shape deviations, contamination, sealing failures, and more.

Today, each flagged defect requires a human decision:

- Is this unit safe? Should it be scrapped, rerouted to B-grade, or repackaged?
- How many units have we lost this run? Are we still going to hit the customer's order?
- If we're going to miss the SLA, what do we do — extend the run, substitute a SKU, or call the customer?

These decisions happen **dozens of times per shift**, under time pressure, by line operators who are also managing equipment. The cognitive load is high, and the information needed (inventory levels, customer contracts, B-grade demand, production capacity) is scattered across systems.

The result: **slow decisions, inconsistent quality calls, and missed SLA signals that only surface when it's too late to recover**.

**FGF Sentinel replaces the manual triage loop with an autonomous agent pipeline.** The moment CV flags a defect, a chain of AI agents instantly:

1. Classifies the defect against the plant's quality policy
2. Determines what actions are even possible given the production context
3. Calculates the dollar value of each option vs. simply discarding
4. Makes a final decision — or escalates to a human when the stakes are too high
5. Updates the batch fulfillment ledger and checks if the customer SLA is at risk
6. Proposes recovery options and drafts a customer status update if the SLA is breached

Humans stay in the loop for the things that matter: food-safety calls, SLA breach responses, and anything the system flags as uncertain. Everything else is handled automatically, in seconds.

---

## Our Agents

FGF Sentinel is built as a **sequential multi-agent pipeline**. Each agent is a focused specialist: it has its own system prompt, its own tools, and one narrow job. Results flow downstream as structured JSON. The orchestrator chains them and handles fallbacks if any agent times out.

```
DefectEvent (from CV)
    │
    ▼
┌─────────────────┐
│  Triage Agent   │  ── triage_defect
└────────┬────────┘
         │ {severity, type, confidence, food_safety_flag}
         ▼
┌─────────────────┐
│  Options Agent  │  ── lookup_run_context, lookup_customer_spec,
└────────┬────────┘     query_repack_paths, check_b_grade_demand
         │ [{action, rationale}, ...]
         ▼
┌─────────────────┐
│  Scorer Agent   │  ── lookup_inventory, calculate_recovery_value,
└────────┬────────┘     check_b_grade_demand
         │ [{action, recovery_value_usd, confidence}, ...]  ranked
         ▼
┌─────────────────┐
│ Decision Agent  │  ── query_recent_defects, log_decision
└────────┬────────┘
         │ AgentDecision {action, reasoning, escalated, ...}
         ▼
┌──────────────────────┐
│ Batch Tracker Agent  │  ── track_batch_fulfillment
└──────────┬───────────┘
           │ BatchLedgerEntry {fulfillment_pct, breached, ...}
           │
      if breached
           ▼
┌──────────────────────────┐
│ Recovery Planner Agent   │  ── propose_recovery_action
└──────────────────────────┘
  → proposals for Line Lead
  → customer draft for Account Manager
```

---

### Agent 1 — Triage Agent

**Job:** Classify the defect.

The CV model gives us a `defect_class` (e.g. `"contamination"`, `"sealing_failure"`) and a `severity_hint`. The Triage Agent overrides that hint with the plant's quality policy: contamination is always `food_safety`, shape deviations are `cosmetic`, and so on.

It also calculates a `confidence` score based on how well-known the defect class is in the lookup table, and sets a `requires_food_safety_review` flag that, once true, forces escalation for the rest of the pipeline — no downstream agent can reverse it.

**Tools:** `triage_defect`

**Output:** `{severity, type, confidence, requires_food_safety_review}`

---

### Agent 2 — Options Agent

**Job:** Determine what we can actually do.

Not every action is available for every defect. A cosmetic blemish can be routed to B-grade if there's demand; a contamination event cannot. A repack is only viable if there's a compatible repack route. Extending the run only makes sense if raw materials allow it.

The Options Agent pulls the production line state, the customer's quality spec, available repackaging routes, and current B-grade buyer demand, then returns only the actions that are genuinely feasible.

**Tools:** `lookup_run_context`, `lookup_customer_spec`, `query_repack_paths`, `check_b_grade_demand`

**Output:** `[{action, rationale}, ...]`

---

### Agent 3 — Scorer Agent

**Job:** Rank the options by business value.

Each viable option from the Options Agent gets a dollar score: how much value is recovered compared to simply discarding the units? The Scorer calculates this precisely — repack cost, B-grade price per unit, disposal cost, raw material value — and produces a ranked list with justifications.

This gives the Decision Agent a quantitative basis for its choice, not just a list of possibilities.

**Tools:** `lookup_inventory`, `calculate_recovery_value`, `check_b_grade_demand`

**Output:** `[{action, recovery_value_usd, vs_discard_delta_usd, confidence, justification}, ...]` ranked best-first

---

### Agent 4 — Decision Agent

**Job:** Make the call — and log it.

The Decision Agent picks the top-scored action, but first checks three hard override conditions:

1. **Food-safety flag** set by Triage → escalate to Line Lead, no exceptions
2. **Confidence below 0.80** → escalate rather than act on a guess
3. **Pattern detected** — same defect type repeated on this line in the last 10 minutes → escalate, because a recurring fault likely needs human investigation

If none of those apply, it takes the best-scored option. Either way, every decision is written to the audit log — action taken, reasoning, recovery value, confidence — so nothing is a black box.

**Tools:** `query_recent_defects`, `log_decision`

**Output:** `AgentDecision {action, reasoning, recovery_value_usd, confidence, escalated}`

---

### Agent 5 — Batch Tracker Agent

**Job:** Keep the fulfillment ledger current and detect SLA breaches.

After every defect decision, the Batch Tracker updates the running count of prime units, B-grade units, and discarded units for the active batch. It then checks whether the defect rate has crossed the customer's SLA threshold (`max_defect_pct`).

This is the agent that turns individual defect events into a batch-level business signal. When `breached` flips to `true`, the orchestrator immediately triggers the Recovery Planner.

**Tools:** `track_batch_fulfillment`

**Output:** `BatchLedgerEntry {fulfillment_pct, sla_threshold, breached, ...}`

---

### Agent 6 — Recovery Planner Agent

**Job:** Propose how to recover — and draft the customer message.

Only fires when the Batch Tracker reports an SLA breach. The Recovery Planner works out what can realistically be done: extend the production run (if raw materials allow), substitute with an approved alternate SKU, or do a partial shipment with a customer notification.

It always proposes `partial_ship` as a guaranteed fallback and marks one option as recommended. It also drafts the customer-facing status update — the message the Account Manager would send to the buyer explaining the situation and what's being done. The draft is ready to review; **the agent never sends it**. Human sign-off is mandatory.

**Tools:** `propose_recovery_action`

**Output:** `{proposals: [...], customer_draft: {subject, body, ready_to_send: false}}`

---

## Design Principles

- **Specialists, not generalists.** Each agent has one job, one set of tools, and one output schema. Narrow scope means predictable behavior and easy debugging.
- **Structured handoffs.** Every inter-agent boundary is strongly typed JSON. No agent interprets prose from another agent.
- **Fallback resilience.** If any agent times out or returns unparseable output, the orchestrator substitutes a safe stub and continues — the pipeline never fully stops during a demo or production event.
- **Escalate when uncertain.** Rather than guessing under low confidence, the system hands control back to a human. Autonomy is only exercised when confidence is high and no safety flags are set.
- **No autonomous outbound communication.** The system drafts; humans send. Every customer-facing action requires an Account Manager to review.
- **Full audit trail.** Every decision, with its reasoning and recovery value, is written to the decisions table. Nothing is implicit.

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI agents | Anthropic Claude (`claude-haiku-4-5`) via the Anthropic Python SDK |
| Backend | FastAPI (Python), deployed on Railway |
| Database | SQLite (batches, customer specs, decisions audit log) |
| Frontend | Next.js 14, TypeScript, Tailwind CSS, deployed on Vercel |
| Streaming | Server-Sent Events (SSE) — agent reasoning streamed to the UI in real time |
| Agent runtime | Custom `AgentRuntime` with per-call timeout (30s), rate-limit retry, and SSE event emission |

---

*Built at TMLS Agentic AI Hackathon 2026 (May 25–29) by Elham Razi and team.*
