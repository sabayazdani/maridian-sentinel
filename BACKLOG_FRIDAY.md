# FGF Sentinel — Friday Demo Sprint

> **NOW: Fri May 29, ~9 AM.** **Demo: 1 PM at Wisedocs.** ~4 hours.
>
> New UI direction (the `front/` Maridian look) locked overnight by Bahar + Matin.
> Goal: ship that UI live, wired to the working agent backend, by **12:30 PM** so we can rehearse once before 1pm.

This is a one-day sprint backlog, separate from the main BACKLOG.md. Every task here is **must-ship for the 1pm demo**. After 12:30 PM, no new work — only bug-fixes.

---

## ⚠️ Revisions made at 9:15 AM (after engineer-tab audit)

1. **F-T5 flow corrected** — drop the `/sim/next-defect` round-trip. Build the DefectEvent client-side from the line ID. Removes the F-T5↔F-T8 ordering deadlock.
2. **F-T11 dep fixed** — was `F-T13` (rehearsal at 12:30) which made it impossible. Now depends on `F-T10 + F-T17` (the breach payload that produces the draft).
3. **F-T17 is a hard dep on F-T11 and F-T16** (silent blocker risk).
4. **F-T16 promoted to P0** (was implied side-task). The fixture-replay endpoint is the single biggest reliability mechanism for 1 PM.
5. **F-T19 added** — Bahar records a 90-sec demo video as last-resort fallback if all live infra dies.
6. **F-T2 expanded** — Anthropic credit balance check (most likely failure mode on stage).
7. **Browser locked** — Chrome only on stage. Not Safari/Arc/Firefox.

---

## How to read this

- **#** — pick your lowest-numbered unblocked task.
- **Status** — ⏳ not started · 🟡 in progress · ✅ done (merged + deployed + tested on the deployed URL)
- **By** — your hard deadline.
- **Branch:** every task = a branch `<name>/F-T<n>`, PR to main, reviewer approves, you merge.
- **Hot-fix exception is in effect all day.** If something blocks the demo on main, fix on a branch, post-merge review is fine.

---

## Status snapshot

| Marker | Count |
|---|---|
| ✅ Done | 4 / 19 (F-T1, F-T2, F-T3, F-T18) |
| 🟡 In progress | 1 (F-T17 — 20/23 smoke passes, 2 real failures) |
| ⏳ Not started | 14 |

**Deployed URLs — USE EXACTLY THESE:**
- **🎯 Demo URL:** https://fgf-sentinel-web.vercel.app/maridian/login.html (the Maridian flow — NEW UI)
- Web root: https://fgf-sentinel-web.vercel.app (still shows old UI at `/` and `/demo` — DO NOT USE for demo)
- API: https://fgf-sentinel-api-production.up.railway.app

## ⚠️ Latency reality (10:00 AM, from F-T2)

**The full agent pipeline takes 30–40 seconds per defect on the live API.** Not 8s as the original F-T2 AC guessed. The pipeline legitimately does ~30 Claude calls (each agent × tool rounds). Latency varies 25–45s run-to-run — Anthropic-side variance, not Railway.

**Three implications:**

1. **F-T6 (Matin, reasoning stream UI):** The stream IS the wow moment for 30 seconds. Make it feel intentional — visible tool icons, agent-name labels, latency badges on each `tool_call_result`. Dead time = bad demo; streaming reasoning = great demo. Don't add a spinner. Add a "Triage agent thinking…" header that updates as each agent starts.

2. **F-T12 (Bahar, demo script):** Script must NOT say "watch for a few seconds." Say: "Watch as Triage → Options → Scorer → Decision each fire — about 30 seconds of live reasoning. This is the agentic loop, no shortcuts." Frame the latency AS the differentiator vs single-shot LLMs.

3. **F-T16 (Saba, fixture replay):** Now even more critical. **If a live run exceeds 60s on stage, Matin toggles `?fixture=1`** (already in F-T6 AC). Saba's fixture latency should mimic real timing (~30s) so it feels live.

## ⚠️ Auto-deploy reliability finding (9:50 AM)

F-T1 push (`c501f1b`) reached GitHub but Vercel's webhook never fired — the build was running for an earlier commit and silently dropped this one. **Manual `vercel --prod` from repo root rescued it.** Implication for the rest of the day:

**After EVERY push to main that matters:**
1. Wait 30 sec
2. Run `vercel ls` — confirm the top deploy is from the commit you just pushed
3. If not, run `vercel --prod` manually (~30 sec)
4. Never trust silence from auto-deploy

This is the #1 demo risk now alongside Anthropic rate-limit. Mahyar owns the verification — if you push code that matters before demo, you also verify the deploy landed.

---

## The flow we're shipping

```
login.html → roles.html → line-portal.html → line-detail.html
                       ↘                             ↑
                         dist-portal.html  ←─────────┘
                         (NEW — must be built)        (recovery flow lands here)
```

**The agent loop must visibly fire from `line-detail.html` "Submit action" button** —
that's the wow moment. Everything else is dressing.

---

## Tasks — execute in this order

### MAHYAR (Infra + integration glue)

| # | Status | ID | Task | By | Deps | AC |
|---|--------|------|------|----|------|-----|
| 1 | ✅ | **F-T1** | Move `front/*` → `web/public/maridian/` and push. Verify the 4 pages render on the deployed Vercel URL. | 9:45 AM | — | DONE 9:50 AM. All 5 pages serve 200 at `https://fgf-sentinel-web.vercel.app/maridian/<page>.html`. **Required manual `vercel --prod` — auto-deploy webhook dropped the push silently** (see auto-deploy reliability note above). |
| 2 | ✅ | **F-T2** | CORS + Railway warm-up + Anthropic credit check. | 10:00 AM | F-T1 | DONE 9:58. CORS `*` ✅. Health 130ms ✅. Sim 133ms ✅. **Full agent SSE: 30–40s per run (NOT <8s — original AC was wrong, LLM round-trips dominate).** Credit check pending Elham (console only). ~$0.10–$0.15/run; 4 more runs budget = ~$0.50. |
| 3 | ✅ | **F-T3** | API health indicator (● API pill in nav). Polls `/health` every 10s, 3s timeout, `no-store`. Tooltip on hover. | 10:30 AM | F-T1 | DONE. Live on `line-detail.html`. **Followup: propagate to `line-portal.html` + `dist-portal.html` (5 min)** so judges see API status before clicking into a line. |
| 4 | ⏳ | **F-T4** | **PR-queue watch + on-call from 10 AM until demo.** Mahyar pings team chat every 30 min from 11 AM asking for blockers. If any PR sits without review for 5 min, anyone merges with a `[hot]` tag in commit message (hot-fix exception per BACKLOG.md §1.5). | through demo | — | Chat shows 30-min pings 11 AM / 11:30 / 12:00 / 12:30. Zero PRs blocked >5 min. |

### MATIN (UI wiring — owns the demo screen)

| # | Status | ID | Task | By | Deps | AC |
|---|--------|------|------|----|------|-----|
| 5 | ⏳ | **F-T5** | In `line-detail.html`, add an SSE consumer in vanilla JS that: on "Submit action" click, **build the DefectEvent client-side** from the current `?line=LINE-X` URL param via the F-T8 mapping (defect_class, severity_hint, event_id, timestamp), then POST it directly to `/agent/process-defect/stream`. Parse the `event: <type>\ndata: <json>\n\n` SSE format — port from `web/lib/processDefectStream.ts`. **Do NOT round-trip through `/sim/next-defect`** — that endpoint rotates through a global counter and would return a defect on the wrong line. | 10:45 AM | F-T1, F-T2, **F-T8** | "Submit action" button triggers a real backend call for the current line. Browser console shows the SSE events arriving. The defect class matches the line clicked. |
| 6 | ⏳ | **F-T6** | Render the agent's reasoning live as the SSE streams in. Use the existing `write-area` or `info-scroll-box` styling. Show each `tool_call_start` / `agent_thinking` / `decision_made` event as a line in the panel, with a fade-in. **The stream takes 30–40s — make it the wow moment, not dead time.** Add an "Agent thinking…" header that updates per agent (Triage → Options → Scorer → Decision). Show latency badge on each `tool_call_result`. **Catch block: if the live endpoint exceeds 60s OR fails, swap the URL to `/agent/replay/<scenario>` via `?fixture=1` query param for F-T16 fallback.** | 11:15 AM | F-T5, F-T16 | Judge clicks "Submit action," sees the agent reasoning stream for 30s with visible per-agent progress, ending with final decision. The streaming itself feels like the demo. Fallback URL works when toggled or after 60s timeout. |
| 7 | ⏳ | **F-T7** | Populate the "Decide" tab dynamically when `decision_made` event arrives. **Map the agent's `DecisionAction` enum** (`continue`, `warn`, `repack`, `route_b_grade`, `extend_run`, `escalate`, `scrap`) **to the UI row labels** (`Stop Line`, `Reduce Speed`, `Recalibrate Oven`, `QA Hold`, `Notify Engineer`). Suggested map: `scrap→Stop Line`, `extend_run→Recalibrate Oven`, `repack/route_b_grade→QA Hold`, `escalate→Notify Engineer`, `warn→Reduce Speed`, `continue→Notify Engineer`. Mark matched row `selected` + checked. Show `recovery_value_usd` in Action Details. **If `recovery_value_usd` is missing/NaN/undefined, render `—`, never the literal `undefined` or `NaN`.** | 11:30 AM | F-T6 | After agent runs, Decide tab highlights the AI's row; Action Details shows dollar recovery (or `—`) + 2-3 line rationale. Enum→label map handles all 7 DecisionAction values. |
| 8 | ⏳ | **F-T8** | Build the **line → defect mapping** in `line-detail.html` (or a shared inline JS file): LINE-1/3/5/6 (green) → cosmetic (`crack`, `shape_variance`); LINE-2/4/7 (red) → food_safety/functional (`contamination`, `burn_mark`, `underbaked`). LINE-2 specifically maps to a breach-triggering scenario for the wow moment. **Critical: this is the INPUT to F-T5, not a follow-up to it.** | 10:30 AM | — | Map function exists, takes line ID, returns a contract-valid `DefectEvent`. LINE-2 reliably triggers breach. |
| 9 | ⏳ | **F-T9** | Polish pass: snackbar shows real agent messages, not "Action submitted successfully"; the existing "Stop Line / Recalibrate Oven / etc." rows should have an "AI Suggested ✨" badge when the agent picks one; loading state while the agent runs. | 12:15 PM | F-T7 | Every static placeholder string is either dynamic or clearly labeled as live agent output. |

### BAHAR (Data + Distributor portal + demo script)

| # | Status | ID | Task | By | Deps | AC |
|---|--------|------|------|----|------|-----|
| 10 | ⏳ | **F-T10** | **Build `front/dist-portal.html`** — the Distributor portal that `roles.html` already links to but doesn't exist. Show pending customer drafts (subject + body + status), match Maridian visual style. Hardcoded mock data is fine for now; can be wired live in F-T11. | 10:30 AM | — | `dist-portal.html` exists in `front/`, matches the visual language of the other pages, shows 3+ mock customer drafts. `roles.html` no longer 404s. |
| 11 | ⏳ | **F-T11** | Add a query to `/api/db/queries.py` (or new endpoint) that returns recent drafted customer updates. Then in `dist-portal.html`, fetch + render them live. **Use the breach-triggering payload Elham documents in F-T17** to create real drafts. | 11:30 AM | F-T10, **F-T17** | Distributor portal shows real drafts pulled from the API, not hardcoded text. Refreshing the page after running the agent in line-detail shows the new draft. |
| 12 | ⏳ | **F-T12** | **Demo script** — check if `docs/demo-script.md` already exists from Wed (per main BACKLOG.md E6-T1). If yes, ADAPT it to the new Maridian flow. If no, write fresh. 4 min. Exact buttons clicked, narration, the 2 wow moments (live agent reasoning + customer draft appearing in Distributor portal), and the contingency line if something stalls. **Script the 30s latency AS the wow** — "Watch as Triage → Options → Scorer → Decision each fire — this is the real agentic loop, no shortcuts." Do NOT say "wait a few seconds." | 11:00 AM | — | Script written, shared with team. Rehearsed solo at least once. Cross-tab handoff to Distributor portal documented explicitly (user opens new tab + refreshes — no auto-signal between tabs). 30s narration covers the agent reasoning stream. |
| 13 | ⏳ | **F-T13** | **Rehearsal lead at 12:30 PM.** Full team, deployed URL only, **Chrome only**. Run the demo twice. Note every bug. | 12:30 PM | F-T1, F-T6, F-T10 | Demo runs end-to-end twice in under 4 min each. Bug list written. |
| 14 | ⏳ | **F-T14** | **Lead the pitch at 1 PM.** Don't improvise new features. Don't apologize for anything that breaks. | 1:00 PM | F-T13, F-T19 | Demo delivered. |
| 19 | ⏳ | **F-T19** | **Last-resort fallback video.** Record a clean 90-sec screen capture of the full demo path end-to-end (right after F-T13 rehearsal). Stash in `docs/demo-fallback.mp4`. If all live infra dies at 12:55 PM, we play the video and narrate over it. | 12:50 PM | F-T13 | `docs/demo-fallback.mp4` exists, plays at full quality, covers login → portal → line-detail → agent reasoning → decision → Distributor draft. Team knows where it is. |

### SABA (Backend support)

| # | Status | ID | Task | By | Deps | AC |
|---|--------|------|------|----|------|-----|
| 15 | ⏳ | **F-T15** | Make sure the seeded DB has at least 3 distinct demo scenarios producing distinct reasoning paths: (a) cosmetic → continue/warn, (b) functional → repack/route_b_grade w/ $ recovery, (c) food_safety → escalate + breach + draft. **The LINE-2 scenario specifically must match the hardcoded Info-tab story:** customer=Metro, sku=SKU-002 (Everything Bagel), batch fulfillment ~85% (so it breaches 95% SLA), defect_class=burn_mark or contamination. The agent's tool outputs must mirror the visible static text — judges shouldn't see "LINE-2/Metro/SKU-002" in the panel and "LINE-4/Loblaws/SKU-007" in the reasoning. | 10:30 AM | — | Three test events ready. LINE-2 reasoning mirrors the static Info-tab story (Metro, SKU-002, BATCH-003-ish, ~85% fulfillment, breach triggers). Test commands documented in `api/smoke_test.py`. |
| 16 | ⏳ | **F-T16** | **P0 — single biggest reliability mechanism.** Build a "fixture mode": endpoint that replays a pre-recorded SSE stream from a previous run. Record streams for each scenario from F-T15 + the breach payload from F-T17. **If Claude rate-limits at 12:55 PM or live run >60s, this saves the demo.** **Replay timing should mimic real (~30s)** — pace the events with `asyncio.sleep` between yields so the fallback feels live, not instant-and-suspicious. | 12:00 PM | F-T15, **F-T17** | `GET /agent/replay/<scenario>` returns a clean pre-recorded SSE stream (one for each of cosmetic/functional/food_safety+breach). Replay completes in ~30s (matches live timing). Matin can fall back via `?fixture=1` in F-T6. |

### ELHAM (Agent reliability + breach path)

| # | Status | ID | Task | By | Deps | AC |
|---|--------|------|------|----|------|-----|
| 17 | 🟡 | **F-T17** | Breach payload + smoke test merged + live on Railway. **20/23 assertions pass. 2 real failures Elham needs to fix:** (1) non-breach run NEVER emits `decision_made` or `done` — the stream trails off mid-reasoning (demo-breaking for LINE-1/3/5/6 cosmetic paths). (2) `batch_updated.breached` is `None`, not `true` (orchestrator emits breach-only follow-up events but the breach flag itself is missing). Breach path works end-to-end + `ready_to_send: false` holds. Bahar (F-T11) + Saba (F-T16) can start on the breach payload; demo can't ship with the non-breach path silently dying. | 10:30 AM HARD | — | 23/23 smoke passes against deployed Railway URL. Non-breach run completes with `decision_made` + `done`. `batch_updated.breached` is `true` on breach. |
| 18 | ✅ | **F-T18** | Reliability hardening: 30s per-agent-call timeout, malformed-JSON fallback degrades to `warn` (not `escalate` — conservative), retry-once on tool failure. **No prompt changes.** | 11:30 AM | F-T17 | DONE (in same PR as F-T17). Pipeline survives one stalled tool. Malformed model output logs + continues. Aligned with observed 30-40s/run reality. |

---

## Coordination rules (4-hour mode)

1. **One reviewer, fast.** Anyone can approve anyone's PR today. Don't wait for "the right" reviewer.
2. **Branch + small PR or direct push to main** — your call per task. Status tasks (BACKLOG flip) = direct push fine. Code changes = branch + PR, even tiny.
3. **Status updates in chat, not in docs.** Mahyar updates this file at end-of-day. Don't merge-conflict over a status emoji today.
4. **No new tasks added after 11 AM.** Anything new = post-demo notes.
5. **12:30 PM rehearsal is non-negotiable** — even if F-T9 polish isn't done, we run what we have.

---

## What "done" looks like at 12:30 PM rehearsal

**Browser lock: Chrome only on stage.** Not Safari, Arc, Firefox, or Edge — Chrome handles SSE cleanest, Safari has buffered streams mid-demo before.

- Open `https://fgf-sentinel-web.vercel.app/maridian/login.html`
- Sign in (anything works)
- Click "Line Operator Portal" → see 7 lines
- Click a red line (LINE-2) → land on `line-detail.html`
- Click through Information tabs (already populated, looks rich)
- Switch to Action tab, click "Submit action"
- **Watch the agent reason live** in the panel — tools fire, thinking streams, decision lands
- Decide tab now shows the agent's recommended action with $ recovery
- **Open Distributor portal in a new tab + refresh** to see the customer draft the agent just produced (no auto-signal between tabs — the user manually opens + refreshes; this is the demo flow, not a bug)

If that loop runs in under 4 minutes without breaking, the demo is ready.

---

## What we're NOT building today

- No analytics dashboard (E5-T8 from the main backlog) — kill it
- No override-capture UI improvements (E5-T9) — the modal in `line-detail.html` is enough
- No batch ledger visualization (E5-T5) — the Information tabs cover this narratively
- No multi-line parallel view, no admin panel, no auth backend (login is decorative)

If anyone proposes building one of those today, the answer is no.
