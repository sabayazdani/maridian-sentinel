# FGF Sentinel — Product Backlog

> **Sprint window:** Mon May 25 – Fri May 29, 2026
> **Submission:** Thursday May 28, 2pm
> **Demo:** Friday May 29 at Wisedocs
> **Status:** v0.2 — restructured to table view on Mon May 25

This is the working backlog. Every task has an execution order, an owner, a day, a priority, dependencies, and one-line acceptance criteria. Check items off as PRs land. **If a task isn't here, it doesn't get built before Wednesday noon.**

For day-by-day per-person view, see [TEAM.md](./TEAM.md). For the design spec, see [`docs/fgf-sentinel-briefing.html`](./docs/fgf-sentinel-briefing.html).

## Status at a glance

**Today: Wed May 27 — Day 3 of 5.** ⚠️ Rehearsal day. No new features after noon (rule §7.1).

| Marker | Meaning | Mon | Tue | Wed | Thu | Fri | Total |
|--------|---------|-----|-----|-----|-----|-----|-------|
| ✅ | Done (merged + deployed) | 9 | 14 | 11 | 0 | 0 | **34 / 47** |
| 🟡 | In progress | 0 | 0 | 0 | 0 | 0 | **0** |
| 🚫 | Blocked | 0 | 0 | 0 | 0 | 0 | **0** |
| ⏳ | Not started | 0 | 0 | 3 | 5 | 1 | **8** |

**🎯 Mon gate: ✅ CLEARED.** End-to-end hello-world streams on deployed URLs.

**✅ Railway deploy fixed (PR #12)** — root dir `/api`, seeded DB at `api/data/sentinel.db`, `next` bumped past CVE.

**✅ EPIC 4 VERIFIED LIVE (Wed PM).** Smoke-tested `/agent/process-defect/stream` on Railway with a real contamination defect → full chain fired: `tool_call_start`/`_result` (13 each), `agent_thinking` (6), `decision_made`, `done`. Triage→Options→Scorer→Decision ran with real tool calls + real seed data (Loblaws/SKU-001, food_safety override 0.97). `batch_updated`/`recovery_proposed`/`draft_ready` fire only on SLA breach. **The demo loop works end-to-end on the deployed URL.** Still to verify: a breach-path event.

Deployed (both live + current):
- Frontend: https://fgf-sentinel-web.vercel.app
- API: https://fgf-sentinel-api-production.up.railway.app (✅ agent pipeline verified)

✅ done Mon: E1-T1 scaffold, E1-T4 contract, E5-T1 layout shell (PR #1), E4-T1 agent runtime (PR #2), E1-T3 Railway, E1-T5 end-to-end hello-world.
✅ done Tue: E2-T1 SQLite schema (PR #6 by Bahar), E2-T2 seed data (PR #6), E3-T1 triage_defect (PR #4 by Elham), E4-T2 Triage agent (PR #4), E5-T4 Decision card + override modal (PR #5 by Matin — hard-rule "overrides captured with reason" satisfied at UI layer).
✅ done Mon (closed Tue): E1-T2 Vercel deploy with auto-deploy on push to main (fully met all 3 AC bullets after repo move to mahyar-jbr).
<<<<<<< HEAD
✅ merged Wed (⚠️ on main but NOT live — Railway stale): all 12 tools (PR #9 Saba), E2-T3 sim endpoint + E2-T4 data layer (PR #11 Bahar). Code is correct + on main; will be live once Railway redeploys.
🟡 in flight:
- E5-T2 Defect simulator panel (PR #7 merged; 4/5 AC met. **Owed:** delete `/web/app/preview/` + `_mocks.ts`; fix placeholder image paths `/mock/defects/*.jpg` that don't exist in `public/`).
- E5-T3 Live reasoning stream (`matin/E5-T3` — SSE panel on `/demo`, wired to simulator).
=======
✅ done Tue/Wed (live + verified): all 12 tools (PR #9 Saba), E2-T3 sim + E2-T4 data layer (PR #11 Bahar), full Epic 4 agent loop (PR #13 Elham), E5-T2 simulator + cleanup (PR #7 + #14 Matin), Railway hotfix (PR #12).
>>>>>>> origin/main

**Conventions added Tue:**
- FE imports contract types via `@shared/*` alias (wired in `web/tsconfig.json` by PR #5). Use `import type { X } from "@shared/contracts"`, not `../../../shared/*`.

---

## 1. How to read this

- **#** — global execution order. Pick the lowest-numbered unblocked task on your plate.
- **Status** — ⏳ not started · 🟡 in progress · ✅ done (AC met + merged + deployed) · 🚫 blocked. Update the moment status changes; don't wait for stand-up.
- **ID** — epic-prefixed (`E1`=Infra, `E2`=Data, `E3`=Tools, `E4`=Agents, `E5`=Frontend, `E6`=Demo). Stable; never reassigned.
- **Owner** — role + person. Pair-OK on anything when blocking.
- **P** — `P0` ship Wed EOD, `P1` ship Thu 2pm, `P2` only if green.
- **Deps** — must be merged + deployed before this can start.
- **AC summary** — full AC at the bottom of this file; one-liner here for orientation.

**A task is `✅` only when:** AC bullets met, PR merged to main, deploys cleanly, no regressions. Local-only doesn't count.

---

## 1.5 Branching & PR workflow (non-negotiable)

**Nobody pushes directly to `main`.** Every task ships through a branch + PR.

### Branch naming

Format: `<name>/<task-id>` — lowercase name, exact task ID from BACKLOG.

| Person | Examples |
|---|---|
| Mahyar | `mahyar/E1-T2`, `mahyar/E4-T9` |
| Bahar | `bahar/E2-T1`, `bahar/E2-T4` |
| Saba | `saba/E3-T1`, `saba/E3-T9` |
| Elham | `elham/E4-T2`, `elham/E4-T6` |
| Matin | `matin/E5-T1`, `matin/E5-T3` |

For paired tasks, the driver's branch + the pair partner is the reviewer. Examples:
- E4-T1 (Mahyar + Elham pair): Elham drives → branch `elham/E4-T1`, Mahyar reviews.
- E4-T5 (Mahyar + Elham pair): Elham drives → `elham/E4-T5`, Mahyar reviews.
- E4-T9 (Mahyar + Elham pair): Mahyar drives → `mahyar/E4-T9`, Elham reviews.

### Workflow per task

1. **Before starting** — pull main, branch off it:
   ```bash
   git checkout main && git pull origin main
   git checkout -b <name>/<task-id>
   ```
2. **Update BACKLOG.md + TEAM.md** to mark the row `🟡 in progress` in your first commit on the branch.
3. **Commit often.** Small commits beat one giant blob — easier to review and revert.
4. **When AC met locally** — open a PR to `main`:
   - **Title:** `<task-id>: <one-line what it does>` (e.g. `E2-T1: SQLite schema with all tables`)
   - **Body:** check off each AC bullet; link related task IDs.
5. **One reviewer approval required.** Reviewer assignment:
   - **Infra / API contract / deploy config / BACKLOG-TEAM changes:** Mahyar reviews.
   - **Paired tasks:** the pair partner reviews.
   - **Everything else:** anyone on the team who's available — ping in chat.
6. **Reviewer's job:** does it meet AC? Will it break the demo? Is it on deployed URLs? Don't bikeshed style.
7. **After merge** — update BACKLOG.md + TEAM.md to `✅` (status counts too). Delete the branch.

### Hot-fix exception
If something is broken on `main` blocking the demo (esp. Wed-Fri), a same-day fix on a branch with **post-merge review** is acceptable. Tell the team in chat before you do it.

### What about BACKLOG.md / TEAM.md edits?
These are shared files. If two people edit them in parallel branches, merge conflicts. Convention:
- **Status updates** (`⏳`→`🟡`→`✅` in your row only) go on your task branch — it's just your row.
- **Structural changes** (adding rows, reassigning owners, changing rules) — Mahyar branch, fast review.

---

## 2. Tech stack — locked (do not propose alternatives)

| Layer | Choice | Notes |
|---|---|---|
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind | App Router, RSC where possible |
| Backend | FastAPI + Python 3.11+ | Async endpoints, Pydantic v2 |
| Agents | Anthropic SDK direct (no LangGraph) | `claude-sonnet-4-5` for agents |
| Data | SQLite (file-based) | Single DB file checked into `/data` |
| Frontend deploy | Vercel | Free tier |
| Backend deploy | Railway | No Postgres add-on for MVP |
| Streaming | Server-Sent Events (SSE) | Agent reasoning to UI |
| Icons | Tabler Icons (CDN) | Match existing mockups |
| Fonts | Geist + Geist Mono + Fraunces | Google Fonts |
| Package mgrs | pnpm 9 (Node), pip (Python) | Lockfiles committed |

**Repo layout:**
```
/web        Next.js app
/api        FastAPI app
/shared     Shared types + contracts (TS + Python mirror)
/data       Seed data + SQLite file
/docs       Briefing, demo script
README.md
BACKLOG.md  ← this file
TEAM.md     Daily ownership grid
```

---

## 3. MVP definition

Sentinel is "done" when, in a live demo, this loop holds end-to-end without breaking:

1. Judge clicks "Simulate next defect" → CV-style event lands at API.
2. Orchestrator runs Triage → Options → Scorer → Decision.
3. Each agent's tool calls stream live to UI with reasoning.
4. A decision renders with recovery value + rationale.
5. Batch Tracker updates ledger; if SLA breach, Recovery Planner proposes Line Lead action + drafts customer status.
6. Aggregate stats update on dashboard.

**Three different defect types in sequence = MVP met.**

---

## 4. Master execution order

Rows are ordered for unblocked execution. If you're idle and your row has no blockers, take it.

### Monday May 25 — the scaffold day

| # | Status | ID | Task | Owner | P | Deps | AC summary |
|---|--------|------|------|------|---|------|------------|
| 1 | ✅ | **E1-T1** | Repo scaffold | Mahyar (Infra) | P0 | — | `pnpm install` works; `/web` boots; `/api` boots; `.gitignore` covers `.next`/`__pycache__`/`*.db`/`.env*`/`node_modules`. Pushed to main in `dd3898a`. |
| 2 | ✅ | **E1-T4** | API contract (TS + Pydantic) | Mahyar (Infra) | P0 | E1-T1 | Types for `DefectEvent`, `AgentDecision`, `ToolCall`, `BatchLedgerEntry`, `RecoveryProposal`, `CustomerFulfillmentDraft` mirrored across `/shared/contracts.ts` + `/api/contracts.py`. Pushed to main in `dd3898a`. |
| 3 | ✅ | **E2-T1** | SQLite schema | Bahar (Data) | P0 | E1-T1 | All tables created in `/api/db/schema.sql`; schema documented in `/shared/schema.md`; runs on app boot via `init_db()` in main.py startup event. |
| 4 | ✅ | **E4-T1** | Claude SDK + tool-use loop | Mahyar + Elham (Infra+Agent, **pair**) | P0 | E1-T1 | `run_agent(prompt, tools, messages)` handles up to 8 tool-call rounds, returns text + trace, streams via async generator. Merged via PR #2. |
| 5 | ✅ | **E5-T1** | Layout shell | Matin (FE) | P0 | E1-T1 | Tailwind tokens + fonts loaded; nav between `/demo`, `/dashboard`, `/specs` works; matches mockup look. Merged in `613b1c3` (PR #1). |
| 6 | ✅ | **E1-T2** | Vercel deploy (web) | Mahyar (Infra) | P0 | E1-T1 | Push to main triggers deploy; placeholder home renders at Vercel URL (`https://fgf-sentinel-web.vercel.app`); `NEXT_PUBLIC_API_URL` env set. Auto-deploy fully wired after repo move to `mahyar-jbr` on Tue AM. |
| 7 | ✅ | **E1-T3** | Railway deploy (api) | Mahyar (Infra) | P0 | E1-T1 | `GET /health` returns `{"ok":true}` from Railway URL; `ANTHROPIC_API_KEY` exposed; CORS allows Vercel domain. Deployed: `https://fgf-sentinel-api-production.up.railway.app`. _Tue followup: tighten `CORS_ORIGINS=*` to exact Vercel URL._ |
| 8 | ✅ | **E2-T2** | Seed data generator | Bahar (Data) | P0 | E2-T1 | 6 SKUs, 6 customers, 1000+ qc_results, 4 demo scenarios; `pnpm seed` rebuilds DB. `data/sentinel.db` committed. |
| 9 | ✅ | **E1-T5** | End-to-end hello-world | Mahyar (Infra) | P0 | E1-T2, E1-T3, E1-T4 | `/web/demo` button streams "thinking..." then "done" from API; **works on deployed URLs, not just local**. Verified at https://fgf-sentinel-web.vercel.app/demo streaming from Railway API. **🎯 Mon gate.** |

**Mon gate (clear before sleeping):** Rows 1–9 all ✅. Miss = cut polish, start Tue earlier.

---

### Tuesday May 26 — tools + first agent path

Backend split: **Saba owns the tool layer (Epic 3 implementations), Bahar owns the data layer (Epic 2 + access).** Elham owns the agents (Epic 4). Saba pairs with Bahar where queries are needed.

| # | Status | ID | Task | Owner | P | Deps | AC summary |
|---|--------|------|------|------|---|------|------------|
| 10 | ✅ | **E2-T4** | Data access layer | Bahar (Data) | P0 | E2-T1 | `/api/db/queries.py` returns typed Pydantic models; only `connection.py` imports `sqlite3`. PR #11. _Note: Saba's 7 tools still use raw `get_db_conn` — not routed through `queries.py` yet. Don't refactor pre-rehearsal._ |
| 11 | ✅ | **E2-T3** | CV defect event mock | Bahar (Data) | P0 | E2-T2 | `/api/sim/next-defect` returns contract-valid `DefectEvent`, cycles all 7 classes, uses `placehold.co` URLs. PR #11. **⚠️ live only after Railway redeploys (currently stale).** |
| 12 | ✅ | **E3-T1** | `triage_defect(event)` | ~~Saba~~ Elham (shipped in PR #4, realigned in PR #8) | P0 | E2-T4 | Returns `{severity, type, confidence, severity_overridden}`; deterministic; covers all 7 defect classes from the realigned contract (`crack`, `burn_mark`, `shape_variance`, `size_out_of_spec`, `contamination`, `missing_topping`, `underbaked`). `severity_overridden` flag lets agent trust canonical table over CV hints. **TESTING_detailed.md still references old class names — update needed.** |
| 13 | ✅ | **E3-T2** | `lookup_run_context(line, ts)` | Saba (Backend) | P0 | E2-T4 | Returns active run `{run_id, sku, customer, target_units, start_time, units_produced_so_far}`. PR #9, `run_context.py`, executes against seeded DB. |
| 14 | ✅ | **E3-T3** | `lookup_customer_spec(sku, customer)` | Saba (Backend) | P0 | E2-T4 | Returns `{cosmetic_tolerance, structural_tolerance, repack_allowed, sla_fill_rate, alt_pack_formats}`; default fallback. PR #9, `customer_spec.py`. |
| 15 | ✅ | **E3-T5** | `check_b_grade_demand(sku, region)` | Saba (Backend) | P0 | E2-T4 | Returns `{units_needed, ppu_b_grade, deadline}`; zeros if no demand. PR #9, `b_grade_demand.py`. |
| 16 | ✅ | **E3-T6** | `lookup_inventory(sku, window)` | Saba (Backend) | P0 | E2-T4 | Returns `{finished_units, raw_materials_available_for_run_extension, next_scheduled_run}`. PR #9, `inventory.py`. |
| 17 | ✅ | **E3-T7** | `calculate_recovery_value(option)` | Saba (Backend) | P0 | — | Pure function; `{ppu_recovery, total_recovery, vs_discard_delta}`; assumptions in docstring. PR #9, `recovery_value.py`. |
| 18 | ✅ | **E3-T8** | `query_recent_defects(line, type, window)` | Saba (Backend) | P0 | E2-T4 | Events in last N min, recency-ordered; default 10 min. PR #9, `recent_defects.py`. |
| 19 | ✅ | **E3-T12** | `log_decision(event_id, action, reasoning, agent_chain)` | Saba (Backend) | P0 | E2-T4 | Writes to `decisions_log`; captures full tool-call chain; queryable for analytics. PR #9, `log_decision.py`. |
| 20 | ✅ | **E3-T4** | `query_repack_paths(sku, customer)` | Saba (Backend) | P1 | E2-T4 | 0+ options `{format, unit_premium_or_discount, lead_time_min}`; empty list when none. PR #9, `repack_paths.py`. |
| 21 | ✅ | **E4-T2** | Triage agent | Elham (Agent) | P0 | E4-T1, E3-T1 | Calls `triage_defect`; outputs `{severity, type, requires_food_safety_review}`; prompt in `/api/agents/prompts/triage.md`. Merged in PR #4 (bundled w/ E3-T1). |
| 22 | ✅ | **E4-T3** | Options agent | Elham (Agent) | P0 | E4-T1, E3-T2/T3/T4/T5 | Calls run-context/spec/repack/b-grade tools; outputs viable actions with rationale. PR #13, `options.py`. Verified live. |
| 23 | ✅ | **E4-T4** | Scorer agent | Elham (Agent) | P0 | E4-T1, E3-T6, E3-T7 | Calls recovery-value + inventory; returns ranked options. PR #13, `scorer.py`. Verified live. |
| 24 | ✅ | **E4-T5** | Decision agent | Elham (Agent) | P0 | E4-T1, E3-T8, E3-T12 | Picks action or escalates; calls `log_decision`. PR #13, `decision.py`. Verified live (`decision_made` fires). |
| 25 | ✅ | **E5-T2** | Defect simulator panel | Matin (FE) | P0 | E1-T5, E2-T3 | "Simulate next defect" button POSTs to `/sim/next-defect`; loading state; queue with `DefectThumbnail` (real photo or severity-colored swatch fallback). PR #7 (panel) + PR #14 (cleanup): `/preview` + `_mocks.ts` deleted, image paths fixed. All 5 AC met. |
| 26 | ✅ | **E5-T4** | Decision card | Matin (FE) | P0 | E1-T5 | Action chip (B-grade green, Discard red, etc.); $ recovery + 2–3 line rationale; Accept/Override buttons; override modal captures reason (required non-empty trim). Merged in PR #5. **Hard-rule "overrides captured with reason" satisfied at UI layer.** `/web/app/preview/` + `_mocks.ts` from this PR must be deleted as part of E5-T2. |
| 27 | ⏳ | **E1-T6** | Logging & error reporting | Mahyar (Infra) | P1 | E1-T5 | Backend logs every tool call `{tool, args, latency_ms}`; failed tool calls return typed error; FE shows non-scary toast |

**Tue gate:** One defect type processes event → decision, streamed to UI. Miss = demo only that one type; drop variety.

---

### Wednesday May 27 — both flows + rehearsal

| # | Status | ID | Task | Owner | P | Deps | AC summary |
|---|--------|------|------|------|---|------|------------|
| 28 | ✅ | **E3-T9** | `track_batch_fulfillment(batch_id)` | Saba (Backend) | P0 | E2-T4 | Returns ledger entry; writes to `batch_ledger`; flags `breached: true` when below SLA. PR #9, `batch_fulfillment.py`. |
| 29 | ✅ | **E3-T10** | `propose_recovery_action(batch, shortfall)` | Saba (Backend) | P0 | E3-T6, E3-T9 | 1–3 options `{type: extend/substitute/partial_ship, units, estimated_time_min, raw_material_ok, cost_estimate_usd, recommended}` (field names per locked `RecoveryProposal` contract). PR #9, `recovery_action.py` — verified field-for-field against contract. |
| 30 | ✅ | **E3-T11** | `draft_fulfillment_update(customer, batch)` | Elham (Agent) | P0 | E3-T9 | Customer draft `{subject, body, tone: matter-of-fact, ready_to_send: false}`. **Folded into E4-T8 Recovery Planner (PR #13)** — `recovery_planner.py` prompt drafts the update, carried by the `draft_ready` SSE event (not a standalone tool). Confirm renders on breach-path live test. |
| 31 | ✅ | **E4-T6** | Orchestrator | Elham (Agent) | P0 | E4-T2/T3/T4/T5 | Triage → Options → Scorer → Decision → Batch Tracker → (Recovery on breach). PR #13, `orchestrator.py`. **Verified live — full chain fires end-to-end on Railway.** |
| 32 | ✅ | **E4-T7** | Batch Tracker agent | Elham (Agent) | P0 | E4-T1, E3-T9 | Calls `track_batch_fulfillment` with decision impact; flags breach. PR #13, `batch_tracker.py`. |
| 33 | ✅ | **E4-T8** | Recovery Planner agent | Elham (Agent) | P0 | E4-T1, E3-T10, E3-T11 | Calls propose-recovery + draft-update; returns `{line_action_proposal, customer_draft}` w/ DRAFT badge. PR #13, `recovery_planner.py`. **Breach-path SSE still to verify.** |
| 34 | ✅ | **E4-T9** | SSE streaming wrapper | Elham (Agent) | P0 | E4-T6 | `/agent/process-defect/stream` emits all 7 event types over SSE. PR #13, wired in `main.py`. **Verified live: 5 of 7 fired on non-breach event (2 breach-only events pending breach test).** |
| 35 | 🟡 | **E5-T3** | Live reasoning stream | Matin (FE) | P0 | E4-T9 | Subscribes to SSE; renders rows with timestamp, mono tool name, args/result, right-aligned latency; auto-scroll; pause on hover |
| 36 | ⏳ | **E5-T5** | Batch ledger live view | Matin (FE) | P0 | E4-T7 | Per-batch row: customer, SKU, units/target, fulfillment %, SLA marker; bar green → amber → red |
| 37 | ⏳ | **E5-T6** | Recovery proposal modal | Matin (FE) | P0 | E4-T8 | Shows 1–3 options + drafted customer status side-by-side; "Approve line action" + "Send to account manager" (enqueues only, no email) |
| 38 | ✅ | **E3-T13** | `notify(role, message, context)` | Saba (Backend) | P1 | E2-T4 | Pushes to notifications queue FE subscribes to; categorized by role. PR #9, `notify.py`. |
| 39 | ⏳ | **E5-T7** | Draft queue (account manager) | Matin (FE) | P1 | E5-T6 | Inbox list of drafts; opening shows full draft with "Mark as sent" (logs review, doesn't send) |
| 40 | ⏳ | **E6-T1** | Demo script v0 | Bahar (Pitch) | P0 | — | 4-min written walkthrough in `/docs/demo-script.md`; 3 defect types; 2 "wow moments"; contingency for hung tool call. **Write before rehearsal.** |
| 41 | ⏳ | **E6-T2** | Wed EOD rehearsal | Bahar (Pitch) + everyone | P0 | E4-T6, E4-T8, E5-T6, E6-T1 | Both flows end-to-end on **deployed URLs**; under 4 min; bugs logged for Thu |

**Wed gate:** Both flows + EOD rehearsal. **No new features after Wed noon.** Miss = cut Recovery Planner, demo defect-decision only.

---

### Thursday May 28 — polish + submit by 2pm

| # | Status | ID | Task | Owner | P | Deps | AC summary |
|---|--------|------|------|------|---|------|------------|
| 42 | ⏳ | **E6-T3** | Edge case + fallback handling | Pitch + Mahyar | P0 | E6-T2 | Tool timeout → graceful retry; malformed tool call → agent retries once; API down → FE shows local fixture trace |
| 43 | ⏳ | **E5-T8** | Aggregate analytics dashboard | Matin (FE) | P0 | E3-T12 | Cards: total decisions, % by action, $ recovery vs blanket discard, % overridden, patterns detected, batches recovered |
| 44 | ⏳ | **E5-T9** | Override capture UI | Matin (FE) | P1 | E5-T4 | Forced reason (3 presets + free text); persists with original reasoning side-by-side; visible in audit view |
| 45 | ⏳ | **E5-T10** | Polish pass | Matin (FE) | P1 | all FE | Loading skeletons; one-line empty states; 150–200ms transitions; no layout shift on first paint |
| 46 | ⏳ | **E6-T4** | Submission package | Bahar (Pitch) | P0 | E6-T2 | **Submitted by Thu 2pm**; 90s screen recording; deployed URL + GitHub link + briefing PDF |

**Thu gate:** Submitted by 2pm. Polish + fallbacks done. Miss = submit at deadline regardless, fix Fri AM.

---

### Friday May 29 — demo at Wisedocs

| # | Status | ID | Task | Owner | P | Deps | AC summary |
|---|--------|------|------|------|---|------|------------|
| 47 | ⏳ | **E6-T5** | Friday demo | Bahar (pitch lead) + Mahyar (ops) | P0 | everything | Pitcher runs script; demo holds; Q&A handled. Don't improvise new features on stage |

---

## 5. Stretch goals (P2 — only after Thu 10am green)

Not MVP. Touch only when polish is fully green.

| Status | ID | Task | One-liner |
|--------|----|------|-----------|
| ⏳ | S1 | Override learning | Feed override patterns into Scorer agent as few-shot examples |
| ⏳ | S2 | Multi-line view | All 3 lines in parallel with batch progress |
| ⏳ | S3 | Defect heatmap | Frequency by line × time-of-day |
| ⏳ | S4 | Mock CV preview | Video pane with bounding boxes appearing on defects |
| ⏳ | S5 | Customer history | 30-day fulfillment perf per customer |
| ⏳ | S6 | Spec admin panel | UI for QA Manager to edit specs (MVP is read-only) |

---

## 6. Day-by-day gates

| Day | Gate | If missed |
|---|---|---|
| **Mon** | Rows 1–9. End-to-end "hello world" on deployed URLs. Schema + seed in DB. Layout shell live. Agent runtime stub. | Cut E5-T10 polish; start Tue earlier. |
| **Tue** | Rows 10–27. One defect type processes event → decision, streamed to UI. | Demo only that one defect type. |
| **Wed** | Rows 28–41. Both flows + **demo script v0** + **EOD rehearsal**. | Cut Recovery Planner — demo defect-decision only. |
| **Thu** | Rows 42–46. **Submitted by 2pm.** Polish + fallbacks done. | Submit at deadline regardless; fix Fri AM. |
| **Fri** | Row 47. Demo at Wisedocs. | Demo what works. Don't improvise. |

---

## 7. Hard rules (non-negotiable)

1. **No new features after Wednesday noon.** Anything new is logged for post-hackathon.
2. **Wed EOD rehearsal is non-negotiable.** Anyone absent reviews the recording before Thu AM.
3. **The agent never sends a customer email autonomously.** Drafts only. Political guardrail that protects the pitch.
4. **Override-driven, not override-overridden.** Every override is captured with reason. Never stripped for perf.
5. **The demo runs on deployed URLs, not localhost.** If localhost works and deployed doesn't, we don't have a demo.

---

## 8. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Agent loop fails mid-stream | Med | High | E6-T3 fallback fixtures; agent retries once on malformed tool calls |
| CV seed data looks fake | Med | Med | Real product photos from open sources; classification matters more than image |
| Recovery Planner over-scoped for Wed | High | High | If behind by Tue EOD, cut to Batch Tracker only; recovery becomes a stub |
| Team disagreement on prompt tuning | Med | Low | Agent lead has final call; prompt PRs require Agent-lead review |
| Vercel/Railway free tier limits | Low | Med | Local-only fallback path documented; demo can run from laptop |
| Someone gets sick | Always | Varies | Cross-train pairs: FE+Agent on E4-T9; Data+Infra on E1-T4 |

---

## 9. Definition of done — every task

- [ ] Work happened on a branch (`<name>/<task-id>`), not directly on `main` (see §1.5)
- [ ] AC bullets met
- [ ] PR opened, reviewed by 1 person (pair partner for paired tasks, Mahyar for infra/contract/deploy)
- [ ] PR merged to `main`
- [ ] Deploys cleanly (no broken build)
- [ ] No regressions on previously-closed tickets
- [ ] BACKLOG.md + TEAM.md updated to `✅` in the merging commit
- [ ] Owner has tagged the next task they're starting

**If something works on a branch but isn't merged, it doesn't exist for sprint purposes.**

---

## 10. Full acceptance criteria (long-form)

Brief AC lives in the tables above. Full AC for each task — including edge cases and notes — was preserved through restructuring; the AC summary column captures the same bar in compressed form. If you need a longer AC discussion for a specific task, raise it in PR review and add to the appendix below.

---

## 11. Appendix — Discovered tasks

*Add new tasks below this line as they emerge. Keep IDs sequential within each epic. Update §4 ordering if a new task changes the critical path.*

*(Empty at Mon May 25 kickoff.)*
