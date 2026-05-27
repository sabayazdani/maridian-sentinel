# FGF Sentinel — Data Layer Technical Reference

Full documentation for the database: schema, seed data strategy, query patterns, and developer guide.
For a high-level summary, see [`DATA_OVERVIEW.md`](./DATA_OVERVIEW.md).

---

## 1. Purpose

Sentinel is an agentic decision system that sits between a computer-vision (CV) layer and the factory floor. Every time the CV camera flags a defective unit, the agent needs to answer twelve questions — in real time — before recommending an action. All twelve answers come from this database.

The database has two jobs:

- **Provide reference data** the agent queries at runtime — customer specs, product definitions, batch state.
- **Capture every output** the agent produces — defect events, decisions, overrides — so the dashboard and audit trail stay live.

The database engine is **SQLite** — a single file at `/data/sentinel.db`, checked into the repository. No server, no credentials, no migrations. The seed script rebuilds the file from scratch in under two seconds.

---

## 2. Schema design

Six tables across four roles:

```
products ──────────────────┐
                           ├──── customer_specs ◄──── customers
                           │
                           └──── batches ──────────── qc_results
                                     │
                                     └──────────────── decision_log
```

| Table | Role | Mutates during shift? |
|---|---|---|
| `products` | Reference | No |
| `customers` | Reference | No |
| `customer_specs` | Contract — primary agent reference | No |
| `batches` | Live ledger — updates every CV event | Yes |
| `qc_results` | Append-only audit | Append only |
| `decision_log` | Append-only audit | Append only |

### 2.1 `products`

One row per SKU. Read-only during a shift; never changes unless a new SKU is added.

| Column | Type | Key | Description |
|---|---|---|---|
| `sku_id` | TEXT | PK | `SKU-001` through `SKU-006` |
| `name` | TEXT | | e.g. `"Classic English Muffin"` |
| `category` | TEXT | | `muffin` · `bagel` · `naan` · `flatbread` · `bun` |
| `shape` | TEXT | | `round` · `oval` · `rectangular` · `square` · `irregular` |
| `weight_target_g` | REAL | | Intended weight per unit in grams |
| `weight_tolerance_g` | REAL | | Acceptable ± deviation in grams |
| `pack_format` | TEXT | | `6-pack` · `12-pack` · `24-pack` · `bulk-tray` · `single` |

**Seeded rows:** Classic English Muffin, Whole Wheat English Muffin, Garlic Naan Large, Mini Sesame Bagel, Sourdough Flatbread, Brioche Slider Bun.

### 2.2 `customers`

One row per customer account. Only three columns; the quality-contract detail lives in `customer_specs`.

| Column | Type | Key | Description |
|---|---|---|---|
| `customer_id` | TEXT | PK | `CUST-001` through `CUST-006` |
| `name` | TEXT | | `Loblaws` · `Tim Hortons` · `Metro` · `Sobeys` · `Bulk Barn` · `Second Harvest` |
| `type` | TEXT | | `retail` · `foodservice` · `wholesale` |

### 2.3 `customer_specs`

**The most important table for agent decision logic.** One row per customer × SKU. Encodes exactly what each customer will accept and which recovery options are contractually permitted.

| Column | Type | Key | Description |
|---|---|---|---|
| `spec_id` | INTEGER | PK | Auto-increment |
| `customer_id` | TEXT | FK | → `customers.customer_id` |
| `sku_id` | TEXT | FK | → `products.sku_id` |
| `max_defect_pct` | REAL | | SLA trigger: `0.05` = 5%. When `defect_qty / produced_qty >= this`, recovery flow fires. |
| `repack_approved` | INTEGER | | `1` = repack into alternate format is allowed |
| `b_grade_approved` | INTEGER | | `1` = B-grade routing at discount is allowed |

UNIQUE on `(customer_id, sku_id)`.

### 2.4 `batches`

One row per active production run. The table the agent watches most closely.

| Column | Type | Key | Description |
|---|---|---|---|
| `batch_id` | TEXT | PK | `BATCH-001` … |
| `sku_id` | TEXT | FK | What product is being made |
| `customer_id` | TEXT | FK | Who ordered — determines which spec to look up |
| `line_id` | TEXT | | `LINE-1` · `LINE-2` · `LINE-3` |
| `target_qty` | INTEGER | | Total units planned |
| `produced_qty` | INTEGER | | Units produced so far |
| `defect_qty` | INTEGER | | Cumulative defects. Core metric: `ROUND(100.0 * defect_qty / produced_qty, 2)` |
| `status` | TEXT | | `in_progress` · `at_risk` · `in_recovery` · `completed` · `failed` |
| `started_at` | TEXT | | ISO 8601 |
| `expected_completion` | TEXT | | ISO 8601 |

### 2.5 `qc_results`

Append-only. One row per defect event. Sentinel reads this; the CV system writes it.

| Column | Type | Key | Description |
|---|---|---|---|
| `result_id` | INTEGER | PK | Auto-increment |
| `batch_id` | TEXT | FK | → `batches.batch_id` |
| `sku_id` | TEXT | FK | Denormalised — fast per-SKU aggregates without joining through batches |
| `timestamp` | TEXT | | ISO 8601. Pattern detection: 3 same type in 10 min = line signal |
| `defect_type` | TEXT | | `crack` · `burn_mark` · `shape_variance` · `size_out_of_spec` · `contamination` · `missing_topping` · `underbaked` |
| `severity` | TEXT | | `cosmetic` · `functional` · `food_safety` |
| `confidence_score` | REAL | | 0.0–1.0. `food_safety` ≥ 0.85 → auto-escalate; < 0.85 → escalate with low-confidence note |

### 2.6 `decision_log`

Append-only. Every agent recommendation. Human overrides are new rows, never edits.

| Column | Type | Key | Description |
|---|---|---|---|
| `decision_id` | INTEGER | PK | Auto-increment |
| `batch_id` | TEXT | FK | → `batches.batch_id` |
| `recommended_action` | TEXT | | `continue` · `warn` · `repack` · `route_b_grade` · `extend_run` · `escalate` · `scrap` |
| `reasoning` | TEXT | | Plain-language explanation for QA review |
| `status` | TEXT | | `pending` · `accepted` · `overridden` · `expired` |
| `created_at` | TEXT | | ISO 8601 |

---

## 3. Seed data strategy

The seed data is not random filler. It is a scripted story with four chapters, each demonstrating a specific agent behaviour.

| Batch | Line / Customer / SKU | Defect rate | SLA | State | Demo moment |
|---|---|---|---|---|---|
| `BATCH-001` | LINE-1 · Loblaws · English Muffin | 3.4% | 4.0% | ✅ Normal | Baseline healthy state. Agent monitors, no action. |
| `BATCH-002` | LINE-2 · Tim Hortons · Naan | 9.0% | 10.0% | ⚠️ Pattern | Burn marks climbing. Agent flagged supervisor before breach. |
| `BATCH-003` | LINE-3 · Loblaws · Mini Bagel | 4.0% | 3.0% | 🚨 Over SLA + food_safety | 2 contamination events. Agent escalated immediately. |
| `BATCH-004` | LINE-1 · Metro · Flatbread | 5.2% | 7.0% | ✓ Completed | Repack accepted. Full audit trail visible on dashboard. |

`random.seed(42)` is set before any random calls — the same run always produces the same rows, the same defect rates, and the same demo story.

---

## 4. Key queries

These are the SQL queries the agent tools use at runtime. Full set in [`queries.sql`](./queries.sql).

### Batch defect rate vs SLA (core trigger)

```sql
SELECT
    b.batch_id,
    ROUND(100.0 * b.defect_qty / b.produced_qty, 2)  AS defect_pct,
    ROUND(cs.max_defect_pct * 100, 2)                AS sla_threshold_pct,
    CASE WHEN (1.0 * b.defect_qty / b.produced_qty) >= cs.max_defect_pct
         THEN 1 ELSE 0 END                           AS sla_breached
FROM batches b
JOIN customer_specs cs ON cs.customer_id = b.customer_id AND cs.sku_id = b.sku_id
WHERE b.batch_id = :batch_id;
```

### Recent defect pattern detection

```sql
SELECT defect_type, severity, COUNT(*) AS event_count
FROM qc_results
WHERE batch_id = :batch_id
  AND timestamp >= datetime('now', :window)
GROUP BY defect_type, severity
ORDER BY event_count DESC;
```

---

## 5. Severity × action reference

| Severity | Confidence | Default agent behaviour |
|---|---|---|
| `cosmetic` | any | Accumulate. Act only if `max_defect_pct` is breached. |
| `functional` | ≥ 0.80 | Accumulate. Flag supervisor if 3+ same type in 10 minutes. |
| `functional` | < 0.80 | Log and flag for human spot-check. |
| `food_safety` | ≥ 0.85 | Immediate `escalate` — stop-line recommendation. |
| `food_safety` | < 0.85 | Immediate `escalate` with low-confidence note. |

---

## 6. Developer guide

### Reset the database

```bash
python data/seed_db.py
# or
pnpm seed
```

### Connect from Python

```python
from db.connection import get_db, get_db_conn

# Simple usage
db = get_db()
row = db.execute("SELECT * FROM batches WHERE batch_id=?", (bid,)).fetchone()
db.close()

# Context manager (auto-commit + close)
with get_db_conn() as db:
    db.execute("UPDATE batches SET defect_qty = defect_qty + 1 WHERE batch_id=?", (bid,))
```

---

### Indexes

Four indexes are created by `schema.sql` to speed up the most common queries:

| Index | Covers |
|---|---|
| `idx_qc_batch_ts` | `qc_results(batch_id, timestamp)` — pattern detection window queries |
| `idx_qc_severity` | `qc_results(severity, timestamp)` — food safety sweep |
| `idx_batch_status` | `batches(status)` — dashboard feed filter |
| `idx_decision_batch` | `decision_log(batch_id, created_at)` — audit timeline |

---

*FGF Sentinel Hackathon · Sprint May 25–29, 2026 · Data role — Bahar*
