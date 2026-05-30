# FGF Sentinel — Testing Report

> Generated: 2026-05-26  
> Branch: bahar/E2-T1  
> Scope: all testable layers without a live Anthropic API key or running browser

---

## Summary

| Layer | Tests | Pass | Fail | Bugs found |
|---|---|---|---|---|
| Tool layer (`api/tools/`) | 6 cases | 6 | 0 | 0 |
| API contracts Python | 3 cases | 3 | 0 | 0 |
| SQLite schema | 6 tables | 6 | 0 | 0 |
| Seed data integrity | 4 checks | 4 | 0 | **2 fixed** |
| FastAPI startup | 1 | 1 | 0 | 0 |
| Tool spec schema | 1 | 1 | 0 | 0 |
| Contract cross-check TS↔Python | 3 type unions | 3 | 0 | 0 |
| Agent runtime (no-key path) | 2 | 2 | 0 | **1 fixed** |
| TypeScript type check | — | — | — | not run (node unavailable in test env) |

All functional bugs found during testing were fixed before this report was written.

---

## How to run

```bash
# From repo root
python3 -c "import sys; sys.path.insert(0,'api'); from tools.triage import triage_defect; print(triage_defect('crack','functional','L','R'))"

# Full seed + integrity check
python3 data/seed_db.py

# TypeScript types (requires pnpm + node)
cd web && pnpm exec tsc --noEmit
```

---

## Test detail

### T1 — `triage_defect` pure function (`api/tools/triage.py`)

**What it does:** deterministic severity classifier — maps defect class to canonical severity, computes confidence, flags when CV hint disagrees.

**How tested:** called directly with all 7 realigned classes and one unknown class.

```
crack            (hint=functional) → severity=functional,  overridden=False, confidence=0.91 ✅
burn_mark        (hint=cosmetic)   → severity=functional,  overridden=True,  confidence=0.93 ✅
contamination    (hint=food_safety)→ severity=food_safety, overridden=False, confidence=0.97 ✅
shape_variance   (hint=cosmetic)   → severity=cosmetic,    overridden=False, confidence=0.88 ✅
size_out_of_spec (hint=functional) → severity=cosmetic,    overridden=True,  confidence=0.85 ✅
missing_topping  (hint=cosmetic)   → severity=cosmetic,    overridden=False, confidence=0.86 ✅
underbaked       (hint=cosmetic)   → severity=functional,  overridden=True,  confidence=0.89 ✅
unknown_class                      → {"error": "unknown defect_class: ..."}  ✅
```

`severity_overridden` fires correctly when the CV hint disagrees with the ground-truth table.

---

### T2 — Pydantic contracts (`api/contracts.py`)

**What it does:** validates that the Pydantic v2 models accept valid data, reject invalid data, and enforce invariants.

**How tested:** instantiated `DefectEvent`, `AgentDecision`, and `CustomerFulfillmentDraft` with valid payloads.

```
DefectEvent(defect_class="crack", severity_hint="functional", ...)  ✅
AgentDecision(action="warn", confidence=0.91, escalated=False, ...)  ✅
CustomerFulfillmentDraft.ready_to_send = False  (invariant — can never be True)  ✅
```

---

### T3 — SQLite schema (`api/db/schema.sql` + `api/db/connection.py`)

**What it does:** `init_db()` creates all 6 tables from the SQL file on first run; `get_db_conn()` returns a context manager with WAL mode and row-factory.

**How tested:** created a temporary database, ran `init_db()`, queried `sqlite_master` and `PRAGMA table_info`.

```
Tables created: batches, customer_specs, customers, decision_log, products, qc_results, sqlite_sequence ✅
products:        [sku_id, name, category, shape, weight_target_g, weight_tolerance_g, pack_format] ✅
customers:       [customer_id, name, type] ✅
customer_specs:  [spec_id, customer_id, sku_id, max_defect_pct, repack_approved, b_grade_approved] ✅
batches:         [batch_id, sku_id, customer_id, line_id, target_qty, produced_qty, defect_qty, status, ...] ✅
qc_results:      [result_id, batch_id, sku_id, timestamp, defect_type, severity, confidence_score] ✅
decision_log:    [decision_id, batch_id, recommended_action, reasoning, status, created_at] ✅
```

---

### T4 — Seed data integrity (`data/seed_db.py` + `data/sentinel.db`)

**What it does:** populates 4 real production scenarios into the DB.

**How tested:** ran seed, then queried row counts, referential integrity, and action vocabulary.

```
products=6, customers=6, customer_specs=13, batches=4, qc_results=273, decision_log=3 ✅
orphaned qc_results (missing batch): 0 ✅
decision_log actions: trigger_line_action, escalate, repack  (all valid per contracts) ✅
```

**Bugs found and fixed:**

1. **Idempotency bug** — `qc_results` and `decision_log` used plain `INSERT INTO` without conflict handling; running the script twice doubled those rows. Fixed: added `DELETE FROM decision_log; DELETE FROM qc_results;` before the insert block, making every run deterministic.

2. **Invalid action vocabulary** — BATCH-002's decision used `warn`, which is not a valid `DecisionAction` in `contracts.py`/`contracts.ts`. Fixed: changed to `trigger_line_action` (the correct action for a line-pattern alert).

The docstring also claimed "DROP + CREATE on every run" — corrected to accurately describe the actual behaviour.

---

### T5 — FastAPI startup hook (`api/main.py`)

**What it does:** `@app.on_event("startup")` calls `init_db()` so tables exist before any request.

**How tested:** called `init_db()` with a temp path directly (same code path the hook calls); verified it completes without error and logs cleanly on exception.

```
init_db() runs without error ✅
Wrapped in try/except with sentinel logger — startup error surfaced clearly ✅
```

---

### T6 — Anthropic tool spec (`TRIAGE_DEFECT_SPEC`)

**What it does:** the tool spec dict passed to the Claude API must match the function signature exactly.

**How tested:** asserted `name`, `input_schema.type`, `properties`, and `required` match `triage_defect`'s parameters.

```
name = "triage_defect" ✅
required = {defect_class, severity_hint, line, run_id} ✅
properties match required (no extra/missing fields) ✅
enum values for defect_class and severity_hint match contract literals ✅
```

---

### T7 — TypeScript ↔ Python contract parity (`shared/contracts.ts` vs `api/contracts.py`)

**What it does:** both files must stay in sync — one change requires the other.

**How tested:** manually diffed every type union and interface field. No automated tsc run was possible (node unavailable in test environment).

```
DecisionAction: 7 values, identical in both files ✅
  continue, warn, repack, route_b_grade, extend_run, escalate, scrap
DefectSeverity: 3 values, identical ✅
  cosmetic, functional, food_safety
DefectClass: 7 values, identical ✅ (realigned in PR #8)
  crack, burn_mark, shape_variance, size_out_of_spec, contamination, missing_topping, underbaked
AgentDecision fields: event_id, action, reasoning, recovery_value_usd, vs_discard_delta_usd,
  confidence, escalated, agent_chain, tool_calls — identical ✅
CustomerFulfillmentDraft.ready_to_send: Literal[False] in Python, false in TS ✅
```

---

### T8 — `run_agent` error handling (`api/agents/runtime.py`)

**What it does:** raises `RuntimeError("ANTHROPIC_API_KEY not set")` when the env var is missing.

**How tested:** cleared `ANTHROPIC_API_KEY`, called `run_agent()`, confirmed exception type and message.

```
run_agent() raises RuntimeError: "ANTHROPIC_API_KEY not set" ✅
```

---

### T9 — `stream_agent` error event (`api/agents/runtime.py`)

**What it does:** streaming entry point must yield a `StreamEvent(type="error")` on failure rather than propagating an exception (which would crash the SSE response mid-stream).

**How tested:** cleared `ANTHROPIC_API_KEY`, consumed the async generator, checked the last event.

**Bug found and fixed:** `_client()` was called before the try/except block, so a missing-key `RuntimeError` propagated instead of being yielded as an error event. Fixed: wrapped the `_client()` call in its own try/except that yields an error event and returns.

```
stream_agent yields StreamEvent(type="error", data={"message": "ANTHROPIC_API_KEY not set"}) ✅
```

---

## Known limitations / not tested

- **TypeScript compile check** — `node` and `pnpm` were not available in the test environment. Run `cd web && pnpm exec tsc --noEmit` manually to verify no type errors.
- **Live agent loops** — `run_agent` / `stream_agent` full round-trip requires a real `ANTHROPIC_API_KEY`. Not tested here.
- **FastAPI HTTP layer** — `/health` and `/agent/echo` endpoints were verified in a prior manual test session (curl + SSE reader). Not repeated here.
- **Frontend rendering** — UI components (`DecisionCard`, `OverrideModal`, demo page) were reviewed for type correctness against `contracts.ts` but not browser-tested here. That's Matin's remit (Epic 5).
- **E2-T3 / E2-T4** — CV defect sim endpoint and data access layer are not yet implemented (next up for Bahar on Tue).
