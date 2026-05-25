# FGF Sentinel — Product Backlog

> **Sprint window:** Mon May 25 – Fri May 29, 2026
> **Submission:** Thursday May 28, 2pm
> **Demo:** Friday May 29 at Wisedocs
> **Status:** v0.1 — locked at kickoff, will grow as we hit technical depth

This is the working backlog. Every task has an ID, an owner role, a day target, and acceptance criteria. Check items off as PRs land. If a task isn't here, it doesn't get built before Wednesday noon.

---

## 1. How to read this doc

**IDs.** Tasks are prefixed by epic (`E1` = Infrastructure, `E2` = Data, `E3` = Tools, `E4` = Agents, `E5` = Frontend, `E6` = Demo). Subscripts are sequential within an epic.

**Owners are roles, not names.** Map them at kickoff:
- **Infra** — repo, deploy, API contract, integration glue
- **Data** — schema, seed data, scoring logic, tool implementations
- **Agent** — orchestrator, prompts, tool-use loop
- **Frontend** — UI from mockups, reasoning stream, dashboards
- **Pitch** — demo script, edge cases, rehearsal owner

**Priority.** `P0` = MVP, must ship Wed EOD. `P1` = polish, ship by Thu 2pm. `P2` = stretch, only if everything else is green.

**Acceptance criteria.** Each task has `AC:` — the bar for "done." If AC isn't met, the task isn't closed.

---

## 2. Tech stack — locked

| Layer | Choice | Notes |
|---|---|---|
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind | App Router, RSC where possible |
| Backend | FastAPI + Python 3.11+ | Async endpoints, Pydantic v2 |
| Agents | Anthropic SDK direct (no LangGraph) | `claude-sonnet-4-5` for agents; keep it simple |
| Data | SQLite (file-based) | Single DB file checked into repo; sqlite3 stdlib only |
| Frontend deploy | Vercel | Free tier fine |
| Backend deploy | Railway | Postgres add-on NOT needed for MVP |
| Streaming | Server-Sent Events (SSE) | For agent reasoning to UI |
| Icons | Tabler Icons (web font CDN) | Match existing mockup language |
| Fonts | Geist (body) + Geist Mono (technical) + Fraunces (display) | Via Google Fonts |

**Repo layout (monorepo):**
```
/sentinel
├── /web              ← Next.js app
├── /api              ← FastAPI app
├── /shared           ← shared types + contracts
├── /data             ← seed CSV/JSON + SQLite file
├── README.md
└── BACKLOG.md        ← this file
```

---

## 3. MVP definition

**Sentinel is "done" for MVP when, in a live demo, the following loop works end-to-end without breaking:**

1. Judge clicks "Simulate next defect" → a CV-style event lands at the API.
2. Orchestrator classifies and routes to Triage → Options → Scorer → Decision.
3. Each agent's tool calls stream live to the UI with reasoning.
4. A decision is rendered with recovery value and rationale.
5. Batch Tracker updates the live ledger; if threshold breached, Recovery Planner proposes a Line Lead action and drafts a customer fulfillment update.
6. Aggregate stats update on the dashboard.

If those six steps work for **three different defect types** in sequence, MVP is met.

---

## 4. Epic 1 — Infrastructure & Deploy

The skeleton everyone else builds into. Owns Monday.

### E1-T1 — Repo scaffold
Initialize monorepo with `/web`, `/api`, `/shared`, `/data`, root `README.md`.
- **AC:** `pnpm install` works at root; `/web` boots with `pnpm dev`; `/api` boots with `uvicorn main:app --reload`; `.gitignore` covers `.next`, `__pycache__`, `*.db`, `.env*`, `node_modules`.
- **Owner:** Infra · **Day:** Mon · **Priority:** P0 · **Dep:** none

### E1-T2 — Vercel deploy (web)
Wire `/web` to Vercel, deploy to a preview URL.
- **AC:** Pushing to main triggers deploy; `/web` shows a placeholder home page at the Vercel URL; env var `NEXT_PUBLIC_API_URL` is set to the Railway URL.
- **Owner:** Infra · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T1

### E1-T3 — Railway deploy (api)
Wire `/api` to Railway, deploy with a `/health` endpoint.
- **AC:** `GET /health` returns `{"ok": true}` from the Railway URL; environment exposes `ANTHROPIC_API_KEY`; CORS allows the Vercel domain.
- **Owner:** Infra · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T1

### E1-T4 — API contract
Define shared TypeScript types and Pydantic models for every payload the FE and BE exchange. Mirror them in `/shared/contracts.md`.
- **AC:** Types defined for: `DefectEvent`, `AgentDecision`, `ToolCall`, `BatchLedgerEntry`, `RecoveryProposal`, `CustomerFulfillmentDraft`; Python and TypeScript versions match field-for-field; document in `/shared/contracts.md`.
- **Owner:** Infra · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T1

### E1-T5 — End-to-end "hello world"
`/web` makes a request to `/api/agent/echo`, gets back a streamed response, renders it.
- **AC:** Visiting `/web/demo` and clicking a button streams "thinking..." then "done" tokens from the API; works on the deployed URLs, not just local.
- **Owner:** Infra · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T2, E1-T3, E1-T4

### E1-T6 — Logging & error reporting
Structured logs on both sides; errors surface to the UI rather than failing silently.
- **AC:** Backend logs every tool call with `{tool, args, latency_ms}`; failed tool calls return a typed error to FE; FE displays a non-scary toast on error.
- **Owner:** Infra · **Day:** Tue · **Priority:** P1 · **Dep:** E1-T5

---

## 5. Epic 2 — Data Layer & Seed

The world the agent reasons about. Owns Monday and bleeds into Tuesday.

### E2-T1 — SQLite schema
Define all tables in `/api/db/schema.sql`. Run on app boot if DB file missing.
- **AC:** Tables created: `facilities` (1 row — our facility), `lines` (3 rows), `skus` (~10 rows), `customers` (Loblaws, Dunkin, Tim Hortons, Foodservice, Outlet), `customer_specs` (per customer × per SKU: cosmetic_tolerance, sla_fill_rate, repack_allowed), `production_runs` (active and historical), `defect_events` (seed events), `b_grade_demand` (per SKU per day), `inventory` (raw materials + finished goods), `batch_ledger` (running fulfillment state), `decisions_log`. Schema documented in `/shared/schema.md`.
- **Owner:** Data · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T1

### E2-T2 — Seed data generator
Script in `/data/seed.py` that populates the DB with realistic-feeling data.
- **AC:** 5 SKUs minimum (cracked muffin, burned naan, misshapen cookie, undersized donut, contaminated bread); 5 customers with different spec strictness; 200+ historical defect events spread across the last 30 days; 3 active production runs; b-grade demand for current day; running `pnpm seed` or `python data/seed.py` rebuilds the DB from scratch.
- **Owner:** Data · **Day:** Mon · **Priority:** P0 · **Dep:** E2-T1

### E2-T3 — CV defect event mock generator
Endpoint `/api/sim/next-defect` that returns a plausible new defect event when the judge clicks the button.
- **AC:** Each call returns one event with `{image_url, defect_class, severity_hint, line, timestamp, run_id}`; rotates through defect types so the demo can show variety; images can be placeholder/static for MVP.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T2

### E2-T4 — Data access layer
Thin Python module `/api/db/queries.py` wrapping all DB reads/writes. No raw SQL in agent code.
- **AC:** Functions exist for every table; all reads return Pydantic models; writes are transactional; module is the only file that imports `sqlite3`.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T1

---

## 6. Epic 3 — Tool Layer

The 13 tools the agents call. Each is a thin Python function backed by the data layer.

### E3-T1 — `triage_defect(event) → DefectTriage`
Classifies severity (cosmetic / functional / food-safety) from the CV event's class and metadata.
- **AC:** Returns `{severity, type, confidence}`; deterministic for the same input; covers all 5 seed defect classes.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T2 — `lookup_run_context(line, timestamp) → RunContext`
Returns the active production run on that line at that time.
- **AC:** Returns `{run_id, sku, customer, target_units, start_time, units_produced_so_far}`; raises if no active run.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T3 — `lookup_customer_spec(sku, customer) → CustomerSpec`
Returns the spec sheet for this SKU × customer combination.
- **AC:** Returns `{cosmetic_tolerance, structural_tolerance, repack_allowed, sla_fill_rate, alt_pack_formats}`; falls back to a default spec if combination not found.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T4 — `query_repack_paths(sku, customer) → list[RepackOption]`
What alternate pack formats are customer-approved for this SKU.
- **AC:** Returns 0+ options each with `{format, unit_premium_or_discount, lead_time_min}`; empty list when no repack approved.
- **Owner:** Data · **Day:** Tue · **Priority:** P1 · **Dep:** E2-T4

### E3-T5 — `check_b_grade_demand(sku, region) → BGradeDemand`
Today's outstanding B-grade outlet demand for this SKU.
- **AC:** Returns `{units_needed, ppu_b_grade, deadline}`; returns zeros if no demand.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T6 — `lookup_inventory(sku, window) → Inventory`
Current finished-goods + raw-materials position relevant to this SKU.
- **AC:** Returns `{finished_units, raw_materials_available_for_run_extension, next_scheduled_run}`.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T7 — `calculate_recovery_value(option) → RecoveryValue`
Net economic outcome for each candidate action.
- **AC:** Accepts `{action, sku, units}`; returns `{ppu_recovery, total_recovery, vs_discard_delta}`; pure function; documented assumptions in docstring.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** none

### E3-T8 — `query_recent_defects(line, type, window) → list[DefectEvent]`
Recent defects of this type on this line — feeds pattern detection.
- **AC:** Returns events in the last N minutes; ordered by recency; default window 10 minutes.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T9 — `track_batch_fulfillment(batch_id) → BatchLedgerEntry`
Updates and returns the live fulfillment state for a batch after each decision.
- **AC:** Returns `{batch_id, target_units, produced_prime, produced_b_grade, discarded, fulfillment_pct, sla_threshold, breached: bool}`; writes back to `batch_ledger` table.
- **Owner:** Data · **Day:** Wed · **Priority:** P0 · **Dep:** E2-T4

### E3-T10 — `propose_recovery_action(batch, shortfall) → list[RecoveryOption]`
Enumerates Line Lead recovery options when batch is in jeopardy.
- **AC:** Returns 1–3 options each with `{type: extend|substitute|partial_ship, units, estimated_time_min, raw_material_check, cost_estimate, recommended: bool}`.
- **Owner:** Data · **Day:** Wed · **Priority:** P0 · **Dep:** E3-T6, E3-T9

### E3-T11 — `draft_fulfillment_update(customer, batch) → CustomerDraft`
Generates the customer-facing fulfillment status. Uses Claude API.
- **AC:** Returns `{subject, body, tone: matter-of-fact, ready_to_send: false}`; body explains what's shipping, when, why; matter-of-fact tone, no apology theatre; pre-Send guardrail flag visible in UI.
- **Owner:** Agent · **Day:** Wed · **Priority:** P0 · **Dep:** E3-T9

### E3-T12 — `log_decision(event_id, action, reasoning, agent_chain) → bool`
Persists the full decision trail for auditability.
- **AC:** Writes to `decisions_log`; captures every tool call in the chain; queryable for the analytics dashboard.
- **Owner:** Data · **Day:** Tue · **Priority:** P0 · **Dep:** E2-T4

### E3-T13 — `notify(role, message, context) → bool`
In-app notification — UI-only for MVP, no real push/email.
- **AC:** Pushes a message onto a notifications queue the FE polls/subscribes to; categorized by role; visible in a corner of the UI.
- **Owner:** Data · **Day:** Wed · **Priority:** P1 · **Dep:** E2-T4

---

## 7. Epic 4 — Agents & Orchestration

Where the project earns the word "agentic." Owns Tuesday and Wednesday.

### E4-T1 — Claude SDK integration + tool-use loop
Generic tool-use harness in `/api/agents/runtime.py`. One function: `run_agent(prompt, tools, messages) → AgentResult`.
- **AC:** Takes a system prompt, a list of tool definitions, and a message history; runs Claude with `tool_use`; handles up to 8 tool-call rounds; returns final text + full tool-call trace; streams partial results via async generator.
- **Owner:** Agent · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T3

### E4-T2 — Triage agent
System prompt + tool whitelist for the Triage specialist.
- **AC:** Given a CV event, calls `triage_defect`; outputs `{severity, type, requires_food_safety_review: bool}`; prompt in `/api/agents/prompts/triage.md`; unit-testable with 5 fixture events.
- **Owner:** Agent · **Day:** Tue · **Priority:** P0 · **Dep:** E4-T1, E3-T1

### E4-T3 — Options agent
Enumerates the viable actions given triage + context.
- **AC:** Calls `lookup_run_context`, `lookup_customer_spec`, `query_repack_paths`, `check_b_grade_demand`; outputs list of viable actions with rationale for each.
- **Owner:** Agent · **Day:** Tue · **Priority:** P0 · **Dep:** E4-T1, E3-T2–T5

### E4-T4 — Scorer agent
Scores the options against factory state.
- **AC:** Calls `calculate_recovery_value`, `lookup_inventory`; returns options ranked with score + one-line justification each.
- **Owner:** Agent · **Day:** Tue · **Priority:** P0 · **Dep:** E4-T1, E3-T6–T7

### E4-T5 — Decision agent
Picks the action or escalates.
- **AC:** Returns one of the 6 actions with full reasoning; checks pattern via `query_recent_defects` before finalizing; if confidence < threshold, escalates with reason; calls `log_decision`.
- **Owner:** Agent · **Day:** Tue · **Priority:** P0 · **Dep:** E4-T1, E3-T8, E3-T12

### E4-T6 — Orchestrator
Top-level router that classifies the event and runs the Decision flow → then the Batch flow.
- **AC:** Single entrypoint `/api/agent/process-defect`; runs Triage → Options → Scorer → Decision in sequence; passes intermediate state; on completion runs Batch Tracker; if breach, runs Recovery Planner; returns full chain trace.
- **Owner:** Agent · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T2–T5

### E4-T7 — Batch Tracker agent
Updates the live ledger after every decision.
- **AC:** Calls `track_batch_fulfillment` with the decision's impact; returns updated ledger entry; flags `breached: true` when fulfillment dips below SLA threshold.
- **Owner:** Agent · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T1, E3-T9

### E4-T8 — Recovery Planner agent
Activates when Batch Tracker reports breach. Proposes Line Lead action and drafts customer status.
- **AC:** Calls `propose_recovery_action` and `draft_fulfillment_update`; returns `{line_action_proposal, customer_draft}`; the draft has a clear "DRAFT — pending account manager review" badge.
- **Owner:** Agent · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T1, E3-T10–T11

### E4-T9 — Streaming wrapper
SSE endpoint that streams tool calls + reasoning as they happen for the UI.
- **AC:** `/api/agent/process-defect/stream` emits events for: `tool_call_start`, `tool_call_result`, `agent_thinking`, `decision_made`, `batch_updated`, `recovery_proposed`, `draft_ready`, `done`; events are JSON over SSE; FE consumes via EventSource.
- **Owner:** Agent · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T6

---

## 8. Epic 5 — Frontend & Demo Surface

What judges see. Owns Tuesday → Thursday.

### E5-T1 — Layout shell
Apply the design language from the team's HTML mockups — beige bg, white cards, system fonts, Tabler icons. App layout with header + main canvas + right rail for notifications.
- **AC:** Color tokens in `tailwind.config.ts`; fonts loaded; navigation between `/demo`, `/dashboard`, `/specs` works; matches the look of the existing form/proposal mockups.
- **Owner:** Frontend · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T2

### E5-T2 — Defect simulator panel
A button labeled "Simulate next defect" with a small queue preview of upcoming defects.
- **AC:** Clicking the button POSTs to `/api/sim/next-defect`, kicks off the agent flow, shows a loading state immediately; queue preview shows defect type icons.
- **Owner:** Frontend · **Day:** Mon · **Priority:** P0 · **Dep:** E1-T5, E2-T3

### E5-T3 — Live reasoning stream component
The scrolling log of tool calls and agent thinking, styled like a terminal but in the project's design language.
- **AC:** Subscribes to the SSE stream from E4-T9; renders each event as a row with timestamp, tool name (monospace), arguments (subtle), result (subtle), latency (right-aligned); auto-scrolls; pauses on hover for inspection.
- **Owner:** Frontend · **Day:** Tue · **Priority:** P0 · **Dep:** E4-T9

### E5-T4 — Decision card
The final decision rendered prominently — action, recovery value, reasoning, quick accept/override controls.
- **AC:** Shows action label as a colored chip (B-grade green, Discard red, etc.); shows $ recovery and rationale in 2–3 lines; "Accept" and "Override" buttons; override modal captures reason.
- **Owner:** Frontend · **Day:** Tue · **Priority:** P0 · **Dep:** E1-T5

### E5-T5 — Batch ledger live view
Sidebar or panel showing each active batch with a fulfillment progress bar — colored by SLA proximity.
- **AC:** Each batch row: customer name, SKU, units produced / target, fulfillment %, SLA threshold marker; bar color shifts green → amber → red as it nears threshold; updates in real time as decisions land.
- **Owner:** Frontend · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T7

### E5-T6 — Recovery proposal modal
When Recovery Planner fires, modal appears with line action proposal + customer status draft side-by-side.
- **AC:** Shows the 1–3 recovery options with cost/time/material check; shows the drafted customer status with subject + body; "Approve line action" and "Send to account manager" buttons; "Send to account manager" enqueues the draft, does NOT email anyone.
- **Owner:** Frontend · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T8

### E5-T7 — Draft queue (account manager view)
A small inbox-style panel showing drafted customer status updates awaiting review.
- **AC:** List of drafts with customer, batch, age, "Open" button; opening shows the full draft with "Mark as sent" button (which just logs that it was reviewed, doesn't actually send).
- **Owner:** Frontend · **Day:** Wed · **Priority:** P1 · **Dep:** E5-T6

### E5-T8 — Aggregate analytics dashboard
The closing screen of the demo: totals across all processed defects.
- **AC:** Cards for: total decisions, % by action, total $ recovery vs blanket discard, % overridden, patterns detected, batches recovered; queries `decisions_log`.
- **Owner:** Frontend · **Day:** Thu · **Priority:** P0 · **Dep:** E3-T12

### E5-T9 — Override capture UI
Already partly in E5-T4 — completes the loop with reason capture and persistence.
- **AC:** Override modal forces a reason (3 preset options + free text); persists to `decisions_log` with original agent reasoning AND override reason side-by-side; visible in audit view.
- **Owner:** Frontend · **Day:** Thu · **Priority:** P1 · **Dep:** E5-T4

### E5-T10 — Polish pass
Spacing, typography, transitions, empty states, loading skeletons.
- **AC:** Every page has loading skeletons; every empty state has a one-line explanation; transitions are 150–200ms; no layout shift on first paint.
- **Owner:** Frontend · **Day:** Thu · **Priority:** P1 · **Dep:** all FE tasks

---

## 9. Epic 6 — Demo & Submission

### E6-T1 — Demo script v0
Written walkthrough of the Friday pitch including the 3 defect types we demo.
- **AC:** 4-minute spoken script in `/docs/demo-script.md`; lists the exact buttons to click; identifies the 2 "wow moments" (recovery flow + aggregate stats); contingency plan for if a tool call hangs.
- **Owner:** Pitch · **Day:** Mon · **Priority:** P0 · **Dep:** none

### E6-T2 — Wednesday EOD rehearsal
Full team runs the demo end-to-end on the deployed URLs.
- **AC:** Both flows work without manual intervention; total time under 4 minutes; everyone has watched it at least once; bugs logged for Thursday.
- **Owner:** Pitch (everyone attends) · **Day:** Wed · **Priority:** P0 · **Dep:** E4-T6, E4-T8, E5-T6

### E6-T3 — Edge case + fallback handling
Demo doesn't break when something goes wrong.
- **AC:** If a tool call times out, UI shows a graceful retry; if the LLM returns a malformed tool call, agent retries once; if the deployed API is down, FE shows a stub trace from a local fixture so the demo can still proceed.
- **Owner:** Pitch + Infra · **Day:** Thu · **Priority:** P0 · **Dep:** E6-T2

### E6-T4 — Submission package
Whatever TMLS requires — video, deck, github link, write-up.
- **AC:** Submitted by Thursday 2pm; includes 90-second screen recording of the demo; includes link to deployed app and GitHub repo; includes the briefing PDF.
- **Owner:** Pitch · **Day:** Thu · **Priority:** P0 · **Dep:** E6-T2

### E6-T5 — Friday demo
Live at Wisedocs.
- **AC:** Pitcher runs through the script; demo holds; Q&A handled. Smile, breathe, don't apologize for anything that breaks.
- **Owner:** Pitch (lead) + Mahyar (ops) · **Day:** Fri · **Priority:** P0 · **Dep:** everything

---

## 10. Stretch goals (P2 — only after Thu 10am)

These are explicitly NOT MVP. We touch them only when the Thursday polish bar is fully green.

- **S1.** Override learning — feed override patterns back into Scorer agent prompt as few-shot examples.
- **S2.** Multi-line view — show all 3 lines running in parallel with their batch progress.
- **S3.** Defect heatmap — visualization of defect frequency by line × time-of-day.
- **S4.** Mock CV detector preview — small video pane showing "the line" with bounding boxes appearing on defects.
- **S5.** Customer history — show last 30 days of fulfillment performance per customer.
- **S6.** Spec admin panel — UI for the QA Manager persona to edit customer specs (read-only for MVP).

---

## 11. Day-by-day milestone gates

Each day has a single "gate" the team must clear before sleeping. If a gate misses, we cut scope, not quality.

| Day | Gate | If missed |
|---|---|---|
| **Mon** | Deployed end-to-end "hello world." Seed data in DB. Layout shell live. | Cut E5-T10 polish; start Tuesday earlier. |
| **Tue** | One defect type processes from event to decision, streamed to UI. | Demo only that one defect type; drop the variety. |
| **Wed** | Both flows (defect + recovery) working. EOD rehearsal happens. | Cut Recovery Planner — demo defect-decision only; lose the customer/batch story. |
| **Thu** | Submitted by 2pm. Polish complete. Fallbacks in place. | Submit at deadline regardless; fix what's broken Friday morning. |
| **Fri** | Demo at Wisedocs. | Demo what works. Don't improvise new features on stage. |

---

## 12. Hard rules (non-negotiable)

1. **No new features after Wednesday noon.** Anything someone wants to add gets logged in the post-hackathon notes.
2. **Wednesday EOD rehearsal is non-negotiable.** Anyone not present is reviewing the recording before Thursday morning.
3. **The agent never sends a customer email autonomously.** Drafts only. This is the political guardrail that protects the pitch.
4. **Override-driven, not override-overridden.** Every QA Tech override is captured with reason. We never strip this for performance.
5. **The demo runs on the deployed URLs, not localhost.** If localhost works but deployed doesn't, we don't have a demo.

---

## 13. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Agent loop fails mid-stream | Medium | High | E6-T3 fallback fixtures; agent retries once on malformed tool calls |
| CV seed data looks fake | Medium | Medium | Use real product photos from open sources; placeholder is fine as long as the classification looks realistic |
| Recovery Planner is over-scoped for Wed | High | High | If behind by Tue EOD, cut to Batch Tracker only — the recovery proposal becomes a stub for demo |
| Team disagreement on prompt tuning | Medium | Low | Agent lead has final call on prompts; PRs to prompts require Agent lead review |
| Vercel/Railway free tier hits limits | Low | Medium | Have a local-only fallback path documented; the demo can run from a laptop if needed |
| Someone gets sick | Always possible | Varies | Cross-train: Frontend pairs with Agent on T9; Data pairs with Infra on T4 |

---

## 14. Definition of done — every task

A task is closed when ALL of these are true:
- [ ] AC bullets met
- [ ] PR merged to main
- [ ] Deploys cleanly (no broken build)
- [ ] No regressions on previously-closed tickets
- [ ] Owner has tagged the next task they're starting

If something works on a branch but isn't merged, it doesn't exist for sprint purposes.

---

*This backlog will grow as we hit technical depth. Add tasks below this line as discovered — keep IDs sequential within each epic.*

## Appendix — Discovered tasks (add below)

*(Empty at kickoff. Add as we go.)*
