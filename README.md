# FGF Sentinel

Agentic decision layer for in-factory defect handling. Built for **TMLS Agentic Hackathon 2026**.

> Computer vision flags a defect on a bakery production line; our agent decides what happens next (discard / route to B-grade / repackage / escalate / trigger line action), tracks the impact against the customer's batch fulfillment, and when a customer SLA threshold breaches, proposes a Line Lead recovery action and drafts a customer status update for an account manager to send.

## Repo layout

```
/web        Next.js 14 (App Router) + TypeScript + Tailwind — deployed on Vercel
/api        FastAPI + Python 3.11+ — deployed on Railway
/shared     Shared types + API contracts (source of truth)
/data       Seed CSV/JSON + SQLite file
/docs       Briefing, demo script, architecture notes
BACKLOG.md  Product backlog (every task, owner, day, AC)
TEAM.md     Who is doing what, when
```

## Local dev

**Prereqs:** Node 20+, pnpm 9+, Python 3.11+

```bash
# Install root + workspace deps
pnpm install

# Web (Next.js, port 3000)
pnpm dev

# API (FastAPI, port 8000) — separate terminal
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

## Deployed URLs

- **Web (Vercel):** _TBD — fill in after E1-T2_
- **API (Railway):** _TBD — fill in after E1-T3_

## Sprint

Mon May 25 – Fri May 29, 2026. Submission Thu 2pm. Demo Fri at Wisedocs.

See [BACKLOG.md](./BACKLOG.md) for the working task list and [TEAM.md](./TEAM.md) for ownership.

## Hard rules

1. No new features after Wednesday noon.
2. Wednesday EOD rehearsal happens regardless.
3. The agent never sends customer emails autonomously. Drafts only.
4. The demo runs on deployed URLs, not localhost.
5. Overrides are captured with reason, always.
