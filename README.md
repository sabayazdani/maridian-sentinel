<div align="center">

# Maridian — Agentic Decision Layer for the Factory Floor

**CV flags the defect. The agent decides what happens next.**

[![Status](https://img.shields.io/badge/status-deployed-success)](https://fgf-sentinel-web.vercel.app/maridian/login.html)
[![Backend](https://img.shields.io/badge/backend-Railway-9333ea)](https://fgf-sentinel-api-production.up.railway.app/health)
[![Frontend](https://img.shields.io/badge/frontend-Vercel-000000)](https://fgf-sentinel-web.vercel.app)
[![License: All Rights Reserved](https://img.shields.io/badge/license-All%20Rights%20Reserved-red.svg)](LICENSE)
[![Built at TMLS 2026](https://img.shields.io/badge/built%20at-TMLS%20Agentic%20Hackathon%202026-c2410c)](https://www.torontomachinelearning.com/)

[**Live Demo**](https://fgf-sentinel-web.vercel.app/maridian/login.html) · [**API**](https://fgf-sentinel-api-production.up.railway.app/health) · [**Briefing Doc**](./docs/fgf-sentinel-briefing.html) · [**Contributors**](./CONTRIBUTORS.md)

</div>

---

<p align="center">
  <a href="https://fgf-sentinel-web.vercel.app/maridian/line-portal.html"><img src="web/public/pitch/shots/line-portal.png" alt="Line Operator Portal — 7 production lines, 4-tile stat strip, enriched rows from real seeded data" width="100%"></a>
</p>

<p align="center">
  <a href="https://fgf-sentinel-web.vercel.app/maridian/line-detail.html?line=LINE-1"><img src="web/public/pitch/shots/line-detail.png" alt="Line detail — AI Recommendation strip, two-column Layout A with agent reasoning panel" width="100%"></a>
  <br><sub><i>Five specialized agents reason through a defect in ~30 seconds: real tool calls, customer specs, dollar-valued recovery proposal, and a drafted customer status update on SLA breach.</i></sub>
</p>

---

## What this is

Maridian is an **agentic decision layer for manufacturing operations**. When a CV system flags a defect on a production line, the platform routes the event through six specialized agents that reason in sequence:

1. **Triage** classifies severity (cosmetic · functional · food-safety) against ground-truth canon
2. **Options** enumerates viable actions against customer specs, repack paths, and B-grade demand
3. **Scorer** ranks each option by recovery value and inventory cost
4. **Decision** picks the action or escalates, then logs the full reasoning trail
5. **Batch Tracker** updates the customer-batch ledger after every decision and flags SLA breach risk
6. **Recovery Planner** fires on SLA breach: proposes line-lead actions and drafts a customer status update for an account manager to review

The whole loop runs in ~30 seconds, end-to-end, on real seeded factory data. Every tool call is logged. Every override is captured with reason. **No customer email is sent autonomously, ever** — a political guardrail that lets real operations teams trust the system.

Maridian's first vertical is **bakery production lines**. We built the platform during the TMLS Agentic Hackathon 2026 in partnership with [FGF Brands](https://fgfbrands.com), one of North America's largest commercial bakeries.

## Why it's interesting

Most agentic AI demos are *single-shot LLMs with tools bolted on*. Maridian is structurally different:

| Single-shot AI | Maridian |
|---|---|
| Sees the defect, guesses an action | 6 specialized agents reason in sequence over real data |
| No audit trail, no replay | Every tool call logged with `{tool, args, latency_ms}` |
| Generic recommendations | Reasons over your customer specs, batch state, inventory |
| Autonomous customer emails | Drafts only — account manager has the steering wheel |
| Override == friction | Override-with-reason is a first-class feature, captured to the audit log |

The system runs **6 agents over 12 typed tools backed by 14 DB tables**. Reasoning streams to the UI live over Server-Sent Events so operators see the agents think, not just the verdict. **No LangGraph, no LangChain** — direct Anthropic SDK tool-use with a hand-built orchestrator.

## Architecture

```mermaid
flowchart LR
  CV[Computer Vision<br/>defect event] --> Orchestrator
  subgraph Orchestrator [Orchestrator · SSE streaming]
    direction LR
    Triage --> Options --> Scorer --> Decision
    Decision -.->|on SLA breach| BatchTracker[Batch Tracker]
    BatchTracker -.-> RecoveryPlanner[Recovery Planner]
  end
  Orchestrator --> Tools[12 Tools<br/>customer specs · inventory ·<br/>recovery value · batch ledger ·<br/>recent defects · log decision · ...]
  Tools --> DB[(SQLite<br/>14 tables<br/>seeded)]
  Orchestrator -->|SSE events| UI[Maridian Web UI<br/>Line Operator + Distributor portals]
  Decision --> Audit[(Decision Log<br/>full reasoning trail)]
```

**Stack:**
- **Agents:** Anthropic SDK (Claude Sonnet → migrated to Haiku for latency) · custom tool-use loop · 6 agents, 12 tools, ~13 tool calls per decision
- **Backend:** FastAPI · Pydantic v2 · SQLite · Server-Sent Events streaming
- **Frontend:** Next.js 14 (App Router) + the Maridian portal (vanilla HTML/CSS/JS) · Geist + Fraunces typography · Tabler icons
- **Infra:** Vercel (web) · Railway (api) · monorepo with shared TypeScript/Pydantic contract
- **Deploy:** auto-deploy from main to both services; verified end-to-end via smoke test against the live URL

## Live demo

- **Operator portal:** [fgf-sentinel-web.vercel.app/maridian/login.html](https://fgf-sentinel-web.vercel.app/maridian/login.html)
- **Distributor portal:** [fgf-sentinel-web.vercel.app/maridian/dist-portal.html](https://fgf-sentinel-web.vercel.app/maridian/dist-portal.html)
- **API health:** [api `/health`](https://fgf-sentinel-api-production.up.railway.app/health)
- **Agent streaming endpoint:** `POST https://fgf-sentinel-api-production.up.railway.app/problems/{problem_id}/analyze/stream`

> **Sign-in note:** the operator portal accepts any non-empty credentials. Click **Line Operator Portal**, pick an action-required line, then hit **Run AI Analysis** to trigger the live agent loop (~30 seconds).

## What's in the box

```
.
├── api/                  # FastAPI service (Python 3.11)
│   ├── agents/           # 6 specialists + orchestrator + Anthropic-SDK runtime
│   ├── tools/            # 12 typed tools backing the agents
│   ├── routers/          # production & distributor REST endpoints
│   ├── db/               # SQLite schema, seed, query layer
│   └── sim/              # CV defect event simulator
├── web/                  # Next.js 14 app + the deployed Maridian UI (web/public/maridian/*)
├── front/                # Maridian working directory — local dev with a tiny Python static server (serve.py)
├── shared/               # TypeScript + Pydantic contract (mirrored)
├── data/                 # Seeded SQLite (14 tables, ~1000+ QC rows)
├── docs/                 # Briefing, data pipeline, internal artifacts
└── CONTRIBUTORS.md       # The team
```

## Local development

**Prereqs:** Node 20+, pnpm 9+, Python 3.11+, an [Anthropic API key](https://console.anthropic.com).

```bash
# 1. Install web deps
pnpm install

# 2. Seed the database (first time only)
python data/seed_db.py

# 3. API
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env — add your ANTHROPIC_API_KEY
uvicorn main:app --reload --port 8001

# 4. Web (separate terminal)
pnpm dev
```

Open [http://localhost:3000/maridian/login.html](http://localhost:3000/maridian/login.html).

## Smoke-test the live API

```bash
python3 api/smoke_test.py https://fgf-sentinel-api-production.up.railway.app
```

The smoke test fires both a non-breach and a breach defect through `/agent/process-defect/stream` and asserts every SSE event type appears: `tool_call_start`, `tool_call_result`, `agent_thinking`, `decision_made`, `batch_updated`, `recovery_proposed`, `draft_ready`, `done`. Useful when verifying deploys.

## Built by

This project was built in five days by a five-person team during the [TMLS Agentic Hackathon 2026](https://www.torontomachinelearning.com/) in Toronto. See [CONTRIBUTORS.md](./CONTRIBUTORS.md) for full team credits and roles.

In partnership with **[FGF Brands](https://fgfbrands.com)** — one of North America's largest commercial bakeries — who provided the operational context, customer-spec data structure, and decision matrix that grounds the agent reasoning.

## Status

**Hackathon build complete.** The product runs end-to-end on deployed URLs, judged at TMLS 2026, and received strong reception from the sponsor judge panel. We're evaluating next steps for a real pilot deployment.

For the technical roadmap and what we'd build next, see [ROADMAP.md](./ROADMAP.md).

## License

**All rights reserved.** This repository is published for portfolio, evaluation, and reference purposes. The Software may not be used, copied, modified, deployed, or incorporated into any work without prior written permission from the Maridian Team. See [LICENSE](./LICENSE) for the full terms. For commercial inquiries, partnerships, or permission requests, reach out to [Mahyar Jaberi on LinkedIn](https://www.linkedin.com/in/mahyar-jaberi/).

---

<div align="center">
<sub>
Maridian · TMLS Agentic Hackathon 2026 · Toronto
</sub>
</div>
