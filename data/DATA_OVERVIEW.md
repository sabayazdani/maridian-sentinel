# FGF Sentinel — Data Layer Overview

> What was built, why it was designed this way, and how it powers the demo.
> For full column definitions and query patterns, see [`DATA_TECHNICAL.md`](./DATA_TECHNICAL.md).

---

## What is the data layer?

Sentinel's agents can't make decisions without data to look up. When a defect hits the camera, the agent needs to know: what customer is this batch for, what are their specs, is there a B-grade buyer available, is this a pattern? All of that comes from one SQLite database file — `sentinel.db` — checked directly into the repository. No server required, no credentials to manage, no infrastructure overhead.

---

## The database — 6 tables, one file

| Table | Type | What it stores |
|---|---|---|
| `products` | Reference | 6 SKUs — English muffin, naan, bagel, flatbread, bun. Shape, weight, pack format. Never changes during a shift. |
| `customers` | Reference | 6 accounts — Loblaws, Tim Hortons, Metro, Sobeys, Bulk Barn, Second Harvest. |
| `customer_specs` | **Contract** | **The most important table.** One row per customer–SKU pair. Sets the defect tolerance (`max_defect_pct`), and whether repacking or B-grade routing is contractually allowed. |
| `batches` | **Live ledger** | One row per active production run. Tracks `produced_qty` and `defect_qty` in real time. When `defect_qty / produced_qty >= max_defect_pct`, the recovery flow fires. |
| `qc_results` | Audit | Append-only. One row per defect event from the CV camera. Records `defect_type`, `severity` (cosmetic / functional / food_safety), and confidence score. |
| `decision_log` | Audit | Append-only. Every agent recommendation — action chosen, full reasoning, and whether a human accepted or overrode it. Never edited, only appended. |

---

## Data flow

```
CV system flags defect
        │
        ▼
qc_results  ◄── one row inserted per defect detected
        │
        ▼
batches  ◄── defect_qty increments; ratio = defect_qty / produced_qty
        │
        ├── ratio < customer_specs.max_defect_pct  →  continue production
        │
        └── ratio ≥ customer_specs.max_defect_pct  →  agent triggers recovery
                                                              │
                                                              ▼
                                                       decision_log
```

---

## The seed data — four scenarios, one demo story

The database isn't filled with random data. It tells a scripted story across four batches, each designed to show a different agent behaviour during the live demo.

| Batch | Line / Customer | State | What the agent shows |
|---|---|---|---|
| `BATCH-001` | LINE-1 / Loblaws | ✅ Normal | Defect rate at 3.4% — under the 4.0% SLA. Agent monitoring with no action needed. Shows the baseline healthy state. |
| `BATCH-002` | LINE-2 / Tim Hortons | ⚠️ Pattern | Burn marks climbing to 9% toward the 10% SLA. Agent has flagged the supervisor. Shows the early-warning detection path. |
| `BATCH-003` | LINE-3 / Loblaws | 🚨 Critical | 2 food_safety contamination events + overall defect rate over Loblaws' 3% SLA. Agent triggered immediate escalation. Shows the critical path. |
| `BATCH-004` | LINE-1 / Metro | ✓ Completed | Finished at 5.2% over Metro's 5% SLA. Agent recommended repack; human accepted. Shows the full audit trail. |

---

## What the agent actually queries

Every tool the agent calls maps to one SQL query. The four most important ones:

| Agent tool | What it queries |
|---|---|
| `lookup_customer_spec()` | Reads `customer_specs` for this customer × SKU pair. Returns `max_defect_pct`, `repack_approved`, `b_grade_approved`. |
| `track_batch_fulfillment()` | Computes live `defect_qty / produced_qty` and compares to `max_defect_pct`. Returns `sla_breached = 1` if the recovery flow should fire. |
| `query_recent_defects()` | Counts defect events by type in the last N minutes. Three identical defect types in 10 minutes = line problem signal. |
| `log_decision()` | Inserts a new row into `decision_log` with the recommended action, full reasoning text, and `created_at` timestamp. |

---

## How to use it

```bash
# Reset the database to a clean seeded state
python data/seed_db.py

# Or via the package script
pnpm seed
```

```python
# Connect from Python (FastAPI)
from db.connection import get_db

db = get_db()
row = db.execute(
    "SELECT * FROM customer_specs WHERE customer_id=? AND sku_id=?",
    (customer_id, sku_id)
).fetchone()
```

The file lives at `/data/sentinel.db`. It is checked into git.

For full column definitions, allowed values, and all 13 query patterns → [`DATA_TECHNICAL.md`](./DATA_TECHNICAL.md).

---

## Scope and constraints

- Database engine: SQLite (file-based, no server)
- Tables: 6
- Seed scenarios: 4 (normal / pattern / critical / completed)
- CV detection is handled externally — `qc_results` is the handoff point
- No raw sensor data (oven temp, line speed) in scope
- No ingredient or allergen tracking in scope

---

*FGF Sentinel Hackathon · Sprint May 25–29, 2026 · Data role — Bahar*
