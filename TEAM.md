# FGF Sentinel — Team & Daily Task Ownership

> **Sprint window:** Mon May 25 – Fri May 29, 2026
> **Repo:** https://github.com/bahar-oveis/TMLS_hacketon-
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
| **TBD** | Pitch | Demo script, rehearsal, submission (Epic 6). **Open — assign by Tue AM.** |

---

## 2. Daily ownership grid

Each cell is the BACKLOG task ID that person is on that day. `→` means rolls into next day. **Bold = P0 must-ship-EOD.**

| Day | Mahyar (Infra) | Bahar (Data) | Saba (Backend) | Elham (Agent) | Matin (Frontend) | Pitch (TBD) |
|---|---|---|---|---|---|---|
| **Mon May 25** | **E1-T1** scaffold → **E1-T2** Vercel → **E1-T3** Railway → **E1-T4** API contract → **E1-T5** hello-world | **E2-T1** SQLite schema → **E2-T2** seed data | (pair w/ Bahar on E2) | **E4-T1** Claude SDK + tool-use loop | **E5-T1** layout shell | **E6-T1** demo script v0 |
| **Tue May 26** | E1-T6 logging; unblock teammates; pair where needed | **E2-T3** sim endpoint, **E2-T4** data access; **E3-T1–T8** tool impls | E3-T1–T8 tool impls (pair w/ Bahar) | **E4-T2** Triage, **E4-T3** Options, **E4-T4** Scorer, **E4-T5** Decision | **E5-T2** simulator, **E5-T3** reasoning stream, **E5-T4** decision card | Demo script revisions; identify edge cases |
| **Wed May 26** ⚠️ rehearsal day | **E4-T9** SSE wiring; deploy verification; **E6-T2 rehearsal lead** | **E3-T9** batch tracker, **E3-T10** recovery propose, **E3-T13** notify | (pair on tools E3) | **E4-T6** orchestrator, **E4-T7** Batch Tracker, **E4-T8** Recovery Planner, **E3-T11** draft fulfillment | **E5-T5** batch ledger, **E5-T6** recovery modal, **E5-T7** draft queue | **E6-T2** rehearsal attendance |
| **Thu May 28** 🎯 submit 2pm | **E6-T3** fallbacks + edge cases | bug fixes from rehearsal | bug fixes from rehearsal | bug fixes from rehearsal | **E5-T8** analytics, **E5-T9** override capture, **E5-T10** polish | **E6-T4** submission package |
| **Fri May 29** 🎤 demo | demo ops support | on-call for bugs | on-call for bugs | on-call for bugs | on-call for bugs | **E6-T5** pitch live |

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

- **Pitch owner not assigned.** Epic 6 has 5 P0 tasks. Default-falls to Mahyar if not resolved Tue AM — and Mahyar can't pitch AND run ops, so this needs a name.
- **Saba/Elham overlap.** Both labeled "Backend" — clarify who owns which tools so we don't duplicate work. Suggest: Elham = agent runtime (Epic 4), Saba = tool implementations (Epic 3) alongside Bahar.
- **Cross-training pairs (from BACKLOG §13):** FE pairs with Agent on E4-T9 streaming. Data pairs with Infra on E1-T4 contract.

---

## 5. How to update this file

- When you start a task, add yourself to the cell.
- When a task is **done + merged + deployed**, strike it (use ~~strikethrough~~).
- When a task is reassigned, edit the cell — don't create a new row.
- If a task isn't in BACKLOG.md, it doesn't go in this table. Add to BACKLOG.md first.
