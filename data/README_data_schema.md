# FGF Sentinel — Data Schema Overview

> This document gives a high-level map of the database used by the Sentinel AI agent.
> For full column-level documentation, see [`DATA_DICTIONARY.md`](./DATA_DICTIONARY.md).

---

## What this database does

Sentinel is a quality-control decision agent for FGF Brands' production lines. The database has one job: give the agent the information it needs to decide what to do when the CV (computer vision) system flags a defect on a batch — and then record what the agent decided.

The CV system handles detection. This database handles everything after that.

---

## Schema at a glance

```
products ──────────────────┐
                           ├──── customer_specs ◄──── customers
                           │
                           └──── batches ──────────── qc_results
                                     │
                                     └──────────────── decision_log
```

| Table | Row = one… | Key role |
|---|---|---|
| `products` | SKU / product type | Describes what is being made |
| `customers` | Customer account | Describes who ordered it |
| `customer_specs` | Customer × SKU contract | Defines what defect rate is acceptable |
| `batches` | Active production run | Live ledger — tracks defect count vs target |
| `qc_results` | Single CV defect event | The raw output from the vision system |
| `decision_log` | Agent decision | Records what the agent recommended and why |

---

## Data flow

```
CV system flags defect
        │
        ▼
qc_results  ◄── one row per defect detected
        │
        ▼
batches  ◄── defect_qty increments; ratio = defect_qty / target_qty
        │
        ├── ratio < customer_specs.max_defect_pct  →  continue production
        │
        └── ratio ≥ customer_specs.max_defect_pct  →  agent triggers recovery
                                                              │
                                                              ▼
                                                       decision_log
```

---

## Scope and constraints

- **Database engine:** SQLite (hackathon) — portable, no server required
- **Tables:** 6
- **Seed scenarios:** 3 (routine shift / pattern emerging / batch in jeopardy)
- **CV detection:** handled externally — `qc_results` receives already-classified events
- **No raw sensor data:** process control (oven temp, line speed) is out of scope
- **No ingredient / allergen tracking:** out of scope for this build

---

## Quick column reference

### products
`sku_id` · `name` · `category` · `shape` · `weight_target_g` · `weight_tolerance_g` · `pack_format`

### customers
`customer_id` · `name` · `type`

### customer_specs
`spec_id` · `customer_id` · `sku_id` · `max_defect_pct` · `repack_approved` · `b_grade_approved`

### batches
`batch_id` · `sku_id` · `customer_id` · `line_id` · `target_qty` · `produced_qty` · `defect_qty` · `status` · `started_at`

### qc_results
`result_id` · `batch_id` · `sku_id` · `timestamp` · `defect_type` · `severity` · `confidence_score`

### decision_log
`decision_id` · `batch_id` · `recommended_action` · `reasoning` · `status` · `created_at`

---

## Relationships

| Relationship | Type |
|---|---|
| `products` → `customer_specs` | one-to-many (one SKU, many customer contracts) |
| `customers` → `customer_specs` | one-to-many (one customer, many SKU contracts) |
| `products` → `batches` | one-to-many (one SKU, many batches) |
| `customers` → `batches` | one-to-many (one customer, many batches) |
| `batches` → `qc_results` | one-to-many (one batch, many defect events) |
| `batches` → `decision_log` | one-to-many (one batch, many agent decisions) |

---

*Last updated: May 2026 · FGF Sentinel Hackathon Team*
