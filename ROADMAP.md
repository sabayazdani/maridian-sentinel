# Roadmap

Maridian shipped a working end-to-end demo at TMLS 2026. This document captures what we'd build next if the project continues past the hackathon.

## Where we are

The MVP loop works on the deployed URL: a CV-flagged defect routes through 7 agents over 12 tools backed by 14 DB tables, returning a ranked recommendation with dollar recovery, audit trail, and (on SLA breach) a drafted customer status update in ~30 seconds. The system runs on real seeded data modeling a multi-line bakery operation with 5 customers and SLA-tracked batches.

## Near-term — productize the demo

| Area | What it needs |
|---|---|
| **Auth** | The login screen is decorative. Real deployment needs SSO + role-based access for line operators, line leads, account managers, QA. |
| **Real CV integration** | We mock the CV defect event. A real deployment integrates with an existing CV vendor (Kitov, Inspekto, custom YOLO pipeline) via webhook or message bus. |
| **Spec admin** | Customer specs and B-grade demand are read-only in the seed. A QA Manager persona needs an editable, versioned UI to maintain these without engineering. |
| **Multi-tenant** | One factory today. A real platform serves multiple bakeries with isolated data and per-tenant tool configurations. |
| **Observability** | Structured logging exists. Production needs OpenTelemetry traces, agent-loop dashboards, and alerting on stalled streams. |

## Mid-term — extend the platform

- **Multi-line / multi-site view** — operator dashboard showing all lines in parallel with real-time fulfillment progress
- **Override learning** — feed captured override reasons back into the Scorer agent as few-shot examples, with explicit human-in-the-loop curation
- **Defect heatmap** — visualization of defect frequency by line × time-of-day to surface root-cause patterns
- **Customer history** — 30 / 90 / annual fulfillment performance per customer, surfaced at decision time
- **Beyond bakery** — the agentic decision pattern generalizes to any vertical with: machine vision flagging defects + customer-specific tolerances + recovery options + audit requirements. Personal care, packaging, snacks.

## Long-term — the actual product hypothesis

The interesting bet is not "AI replaces line operators." It's:

> **A factory ops team trusts an AI recommendation when the recommendation cites the customer spec it consulted, the inventory it checked, the recent defect pattern it weighed, and an account manager can see and edit the customer-facing draft before it sends.**

Maridian is one demonstration of that hypothesis. If it holds, the platform expands to adjacent decision surfaces in manufacturing — recovery planning during shortages, customer communications around quality incidents, predictive maintenance routing — anywhere a human currently deliberates over partial information without the audit trail their compliance team wants.

## What stays out of scope

- A general-purpose agent framework. The world has LangGraph, AutoGen, OpenAI Assistants. We built directly on the Anthropic SDK with a small, hand-built orchestrator because the abstractions in those frameworks didn't fit the decision-matrix pattern we needed. The orchestrator stays small and domain-specific.
- A code-gen / no-code agent builder. Maridian's value is the specific reasoning chain wired to the specific data and the specific guardrails — not the substrate for letting non-engineers wire arbitrary agents.

## How to get involved

If you work in manufacturing operations, packaging, or food production and this resonates, the team is at [CONTRIBUTORS.md](./CONTRIBUTORS.md). Reach out.
