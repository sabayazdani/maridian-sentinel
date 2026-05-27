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
