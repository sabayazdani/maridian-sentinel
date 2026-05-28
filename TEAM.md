# FGF Sentinel — Team & Daily Task Ownership

> **Sprint window:** Mon May 25 – Fri May 29, 2026
> **Repo:** https://github.com/mahyar-jbr/TMLS_hacketon- _(moved from `bahar-oveis/` Tue AM for admin/deploy access)_
> **Last updated:** Mon May 25, 2026 (kickoff)

This is the single source of truth for **who is doing what, when**. Mirror BACKLOG.md task IDs — never invent new ones here.

---

## 1. Roles

| Person | Role | Owns |
|---|---|---|
| **Mahyar** | Infra lead + Coordinator | Repo, deploy pipelines, API contract, integration glue, scope discipline. Available to pair on any epic when needed. |
| **Bahar** | Data / Database | SQLite schema, seed data, data access layer, tool implementations (Epic 2 + most of Epic 3). Repo owner. |
| **Saba** | Backend | Tool layer, scoring logic, backend services (Epic 3 collaborator). |
| **Elham** | Backend + Agent | Agent runtime, orchestrator, tool-use loop (Epic 4). |
| **Matin** | Frontend | Entire Epic 5 — layout, simulator, reasoning stream, decision card, dashboards. |
| **Bahar** | Pitch (+ Data) | **Owns Epic 6 — demo script, rehearsal, submission, Fri pitch.** Data work (Epic 2) complete; now leads the demo. Assigned Wed PM. |

---

## 2. Daily ownership grid

Each cell is the BACKLOG task ID that person is on that day, prefixed with status. Status legend: ⏳ not started · 🟡 in progress · ✅ done (merged + deployed) · 🚫 blocked. **Bold = P0 must-ship-EOD.**

When you finish a task: change ⏳/🟡 to ✅ in **both** this file and BACKLOG.md §4 in the same commit. Drift between these two files is how the team loses track.

**Branch rule (see BACKLOG §1.5):** nobody pushes to `main`. Work on `<name>/<task-id>` (e.g. `bahar/E2-T1`), open a PR, 1 reviewer approval, then merge. Status flips ⏳→🟡 on your first commit, 🟡→✅ in the merging commit.

| Day | Mahyar (Infra) | Bahar (Data) | Saba (Backend) | Elham (Agent) | Matin (Frontend) | Pitch (TBD) |
|---|---|---|---|---|---|---|
| **Mon May 25** | ✅ **E1-T1** · ✅ **E1-T4** · ✅ **E1-T2** Vercel (auto-deploy wired Tue AM after repo move) · ✅ **E1-T3** Railway · ✅ **E1-T5** hello-world (🎯 Mon gate) · ✅ **E4-T1** pair w/ Elham | ✅ **E2-T1** SQLite schema (PR #6) · ✅ **E2-T2** seed data (PR #6) | (pair w/ Bahar on E2 if needed) | ✅ **E4-T1** Claude SDK loop | ✅ **E5-T1** layout shell | _(no script Mon — moved to Wed)_ |
<<<<<<< HEAD
| **Tue May 26** | ⏳ E1-T6 logging · unblock teammates · ⏳ **E4-T5** Decision pair w/ Elham | ✅ **E2-T1** schema · ✅ **E2-T2** seed · ✅ **E2-T3** sim endpoint · ✅ **E2-T4** data access | **✅ ALL 11 TOOLS (PR #9):** E3-T1 triage · E3-T2 run-ctx · E3-T3 cust-spec · E3-T4 repack · E3-T5 b-grade · E3-T6 inventory · E3-T7 recovery-value · E3-T8 recent-defects · E3-T9 batch-fulfillment · E3-T10 recovery-action · E3-T12 log-decision · E3-T13 notify | ✅ **E4-T2** Triage (PR #4) · ⏳ **E4-T3** Options · ⏳ **E4-T4** Scorer · ⏳ **E4-T5** Decision (pair w/ Mahyar) | 🟡 **E5-T2** simulator (PR #7; owes /preview cleanup + image fix) · ✅ **E5-T4** decision card (PR #5/10) | _(no script yet — defer to Wed)_ |
| **Wed May 27** ⚠️ rehearsal day | ⏳ **E4-T9** SSE pair · ⏳ **E3-T11** draft pair · ⏳ **E4-T8** Recovery pair · deploy verification · ⏳ **E6-T2** rehearsal lead | (Tue spillover only) | ⏳ **E3-T9** batch tracker · ⏳ **E3-T10** recovery propose · ⏳ **E3-T13** notify | ⏳ **E4-T6** orchestrator · ⏳ **E4-T7** Batch Tracker · ⏳ **E4-T8** Recovery (pair w/ Mahyar) · ⏳ **E3-T11** draft (pair w/ Mahyar) | 🟡 **E5-T3** reasoning stream · ⏳ **E5-T5** batch ledger · ⏳ **E5-T6** recovery modal · ⏳ **E5-T7** draft queue | ⏳ **E6-T1** demo script v0 (must finish before E6-T2) · ⏳ **E6-T2** rehearsal attendance |
=======
| **Tue May 26** | ⏳ E1-T6 logging · unblock teammates · ⏳ **E4-T5** Decision pair w/ Elham | ✅ **E2-T1** schema · ✅ **E2-T2** seed · ✅ **E2-T3** sim endpoint · ✅ **E2-T4** data access | **✅ ALL 11 TOOLS (PR #9):** E3-T1 triage · E3-T2 run-ctx · E3-T3 cust-spec · E3-T4 repack · E3-T5 b-grade · E3-T6 inventory · E3-T7 recovery-value · E3-T8 recent-defects · E3-T9 batch-fulfillment · E3-T10 recovery-action · E3-T12 log-decision · E3-T13 notify | ✅ **E4-T2** Triage (PR #4) · ⏳ **E4-T3** Options · ⏳ **E4-T4** Scorer · ⏳ **E4-T5** Decision (pair w/ Mahyar) | ✅ **E5-T2** simulator (PR #7 + cleanup on `matin/E5-T2`) · ✅ **E5-T4** decision card (PR #5/10) | _(no script yet — defer to Wed)_ |
| **Wed May 27** ⚠️ rehearsal day | ⏳ **E4-T9** SSE pair · ⏳ **E3-T11** draft pair · ⏳ **E4-T8** Recovery pair · deploy verification · ⏳ **E6-T2** rehearsal lead | (Tue spillover only) | ⏳ **E3-T9** batch tracker · ⏳ **E3-T10** recovery propose · ⏳ **E3-T13** notify | ⏳ **E4-T6** orchestrator · ⏳ **E4-T7** Batch Tracker · ⏳ **E4-T8** Recovery (pair w/ Mahyar) · ⏳ **E3-T11** draft (pair w/ Mahyar) | ⏳ **E5-T3** reasoning stream · ⏳ **E5-T5** batch ledger · ⏳ **E5-T6** recovery modal · ⏳ **E5-T7** draft queue | ⏳ **E6-T1** demo script v0 (must finish before E6-T2) · ⏳ **E6-T2** rehearsal attendance |
>>>>>>> origin/main
| **Thu May 28** 🎯 submit 2pm | ⏳ **E6-T3** fallbacks | bug fixes from rehearsal | bug fixes from rehearsal | bug fixes from rehearsal | ⏳ **E5-T8** analytics · ⏳ **E5-T9** override · ⏳ **E5-T10** polish | ⏳ **E6-T4** submission package |
| **Fri May 29** 🎤 demo | demo ops support | on-call for bugs | on-call for bugs | on-call for bugs | on-call for bugs | ⏳ **E6-T5** pitch live |

---

## 3. Day gates (must clear before sleeping)

| Day | Gate | Owner accountability |
|---|---|---|
| Mon | E1-T1 through E1-T5 merged + deployed. Schema + seed in DB. Layout shell live. | Mahyar (infra), Bahar (data), Matin (FE) |
| Tue | One defect type processes end-to-end, streamed to UI. | Elham (agents), Bahar (tools), Matin (FE) |
| Wed | Both flows working. **EOD rehearsal happens.** | Whole team |
| Thu | **Submitted by 2pm.** Polish + fallbacks done. | Pitch + Mahyar |
| Fri | Demo at Wisedocs. | Pitch lead + Mahyar (ops) |

---

## 4. Open items / risks

- **Pitch owner — RESOLVED (Wed PM): Bahar.** Her Data epic is done; she takes Epic 6 (demo script, rehearsal, submission, Fri pitch). Frees Mahyar to run ops, not pitch.
- **Saba/Elham backend split — RESOLVED:** Elham = agents (Epic 4), Saba = tool implementations (Epic 3). Bahar = data layer (Epic 2 + E2-T4 access layer).
- **Mahyar pair-load:** Mon E4-T1, Tue E4-T5, Wed E3-T11 + E4-T8 + E4-T9. Confirmed by Mahyar — these are pairing slots, not takeover. Elham drives, Mahyar reviews + unblocks.
- **Demo script deferred to Wed:** Risk that rehearsal Wed EOD happens without a script. Mitigation: E6-T1 is row 40 (Wed), strictly before E6-T2 rehearsal in row 41.

---

## 5. How to update this file

- When you start a task, add yourself to the cell.
- When a task is **done + merged + deployed**, strike it (use ~~strikethrough~~).
- When a task is reassigned, edit the cell — don't create a new row.
- If a task isn't in BACKLOG.md, it doesn't go in this table. Add to BACKLOG.md first.
