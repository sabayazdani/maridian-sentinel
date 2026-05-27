# FGF Sentinel — Testing Summary

> 2026-05-27 · branch `bahar/E2-T1` · tested without a live API key or browser

---

## What passed

| Layer | Result |
|---|---|
| `triage_defect` — all 5 defect classes + unknown input | ✅ |
| Pydantic contracts — `DefectEvent`, `AgentDecision`, `CustomerFulfillmentDraft` | ✅ |
| `CustomerFulfillmentDraft.ready_to_send` is always `False` (guardrail) | ✅ |
| SQLite schema — all 6 tables created, correct columns, FKs | ✅ |
| Seed data — row counts, referential integrity, action vocab | ✅ |
| FastAPI startup hook — `init_db()` runs cleanly | ✅ |
| `TRIAGE_DEFECT_SPEC` — tool spec matches function signature | ✅ |
| TypeScript ↔ Python contracts — every type union field-for-field identical | ✅ |
| `run_agent` — raises `RuntimeError` cleanly when API key missing | ✅ |
| `stream_agent` — yields `error` event when API key missing | ✅ |

---

## Bugs found and fixed

**1. Seed not idempotent** (`data/seed_db.py`)  
`qc_results` and `decision_log` used plain `INSERT` with no conflict guard — running the script twice doubled those rows. The DB had 1638 QC rows instead of 273 after multiple runs.  
Fix: added `DELETE FROM` for those two tables before the insert block.

**2. Invalid action in seed data** (`data/seed_db.py`)  
BATCH-002's decision used `"warn"`, which is not a valid `DecisionAction` in either `contracts.py` or `contracts.ts`.  
Fix: changed to `"trigger_line_action"`.

**3. `stream_agent` crash on missing API key** (`api/agents/runtime.py`)  
`_client()` was called before the `try/except`, so a missing key raised an unhandled exception mid-stream instead of yielding an `error` SSE event.  
Fix: wrapped `_client()` in its own `try/except` that yields `StreamEvent(type="error")` and returns.

---

## Not tested (needs live environment)

- Full agent loop — requires `ANTHROPIC_API_KEY`
- `/health` and `/agent/echo` HTTP endpoints — verified manually in a prior session
- TypeScript compile — `node`/`pnpm` unavailable in test env; run `cd web && pnpm exec tsc --noEmit`
- Frontend rendering — UI components reviewed for type parity, not browser-tested
- E2-T3 / E2-T4 — not yet implemented

---

Full test log: [`TESTING_detailed.md`](TESTING_detailed.md)
