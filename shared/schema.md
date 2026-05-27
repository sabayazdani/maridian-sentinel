# FGF Sentinel — Database Schema

Source of truth for the SQLite schema used by `/api`. Six tables across two roles: reference data (read-only) and operational data (live + append-only).

> See also: [`/data/DATA_DICTIONARY.md`](../data/DATA_DICTIONARY.md) for full column docs · [`/api/db/schema.sql`](../api/db/schema.sql) for the DDL · [`/data/queries.sql`](../data/queries.sql) for all 13 named queries.

```
products ──────────────────┐
                           ├──── customer_specs ◄──── customers
                           │
                           └──── batches ──────────── qc_results
                                     │
                                     └──────────────── decision_log
```

| Table | Role | Mutates? |
|---|---|---|
| `products` | Reference — SKU definitions | No |
| `customers` | Reference — account list | No |
| `customer_specs` | Contract — per-customer defect tolerances | No |
| `batches` | Live ledger — tracks defect rate per run | Yes |
| `qc_results` | Audit — one row per CV defect event | Append only |
| `decision_log` | Audit — one row per agent decision | Append only |

---

## `products`

One row per SKU. Read-only during a shift.

| Column | Type | Description |
|---|---|---|
| `sku_id` | TEXT PK | `SKU-001` … `SKU-006` |
| `name` | TEXT | Human-readable name, e.g. `"Classic English Muffin"` |
| `category` | TEXT | `muffin` · `bagel` · `naan` · `flatbread` · `bun` |
| `shape` | TEXT | `round` · `oval` · `rectangular` · `square` · `irregular` |
| `weight_target_g` | REAL | Intended unit weight in grams |
| `weight_tolerance_g` | REAL | Acceptable ± deviation in grams |
| `pack_format` | TEXT | `6-pack` · `12-pack` · `24-pack` · `bulk-tray` · `single` |

---

## `customers`

One row per customer account. Quality contract detail lives in `customer_specs`.

| Column | Type | Description |
|---|---|---|
| `customer_id` | TEXT PK | `CUST-001` … `CUST-006` |
| `name` | TEXT | `Loblaws` · `Tim Hortons` · `Metro` · `Sobeys` · `Bulk Barn` · `Second Harvest` |
| `type` | TEXT | `retail` · `foodservice` · `wholesale` |

---

## `customer_specs`

**Most important table for agent decision logic.** One row per customer × SKU pair. Encodes what each customer will accept and which recovery options are contractually allowed.

| Column | Type | Description |
|---|---|---|
| `spec_id` | INTEGER PK | Auto-increment |
| `customer_id` | TEXT FK | → `customers.customer_id` |
| `sku_id` | TEXT FK | → `products.sku_id` |
| `max_defect_pct` | REAL | SLA threshold, e.g. `0.05` = 5%. When `batches.defect_qty / batches.produced_qty >= this value`, recovery flow fires. |
| `repack_approved` | INTEGER | `1` = repacking into alternate format is contractually allowed |
| `b_grade_approved` | INTEGER | `1` = B-grade routing (cosmetically imperfect at discount) is allowed |

UNIQUE constraint on `(customer_id, sku_id)`.

---

## `batches`

Live ledger. One row per active production run. The table the agent watches most closely.

| Column | Type | Description |
|---|---|---|
| `batch_id` | TEXT PK | `BATCH-001` … |
| `sku_id` | TEXT FK | → `products.sku_id` |
| `customer_id` | TEXT FK | → `customers.customer_id` — determines which spec row to use |
| `line_id` | TEXT | `LINE-1` · `LINE-2` · `LINE-3` |
| `target_qty` | INTEGER | Total units planned |
| `produced_qty` | INTEGER | Units produced so far |
| `defect_qty` | INTEGER | Cumulative CV-flagged defects. Core metric: `defect_qty / produced_qty` |
| `status` | TEXT | `in_progress` · `at_risk` · `in_recovery` · `completed` · `failed` |
| `started_at` | TEXT | ISO 8601 |
| `expected_completion` | TEXT | ISO 8601 |

---

## `qc_results`

Append-only. One row per defect event. Sentinel reads this; the CV system writes it.

| Column | Type | Description |
|---|---|---|
| `result_id` | INTEGER PK | Auto-increment |
| `batch_id` | TEXT FK | → `batches.batch_id` |
| `sku_id` | TEXT FK | Denormalised from batch — faster per-SKU aggregates |
| `timestamp` | TEXT | ISO 8601. Used for pattern detection (3 same defect in 10 min = line signal) |
| `defect_type` | TEXT | `crack` · `burn_mark` · `shape_variance` · `size_out_of_spec` · `contamination` · `missing_topping` · `underbaked` |
| `severity` | TEXT | `cosmetic` · `functional` · `food_safety` |
| `confidence_score` | REAL | 0.0–1.0. Controls auto-act vs escalate logic. |

---

## `decision_log`

Append-only. Every agent recommendation with full reasoning. Human overrides are new rows, never edits.

| Column | Type | Description |
|---|---|---|
| `decision_id` | INTEGER PK | Auto-increment |
| `batch_id` | TEXT FK | → `batches.batch_id` |
| `recommended_action` | TEXT | `continue` · `warn` · `repack` · `route_b_grade` · `extend_run` · `escalate` · `scrap` |
| `reasoning` | TEXT | Plain-language explanation for QA review |
| `status` | TEXT | `pending` · `accepted` · `overridden` · `expired` |
| `created_at` | TEXT | ISO 8601 |

---

## Severity × action reference

| Severity | Confidence | Default agent behaviour |
|---|---|---|
| `cosmetic` | any | Accumulate. Act only if `max_defect_pct` is breached. |
| `functional` | ≥ 0.80 | Accumulate. Flag supervisor if 3+ same type in 10 min. |
| `functional` | < 0.80 | Log and flag for human spot-check. |
| `food_safety` | ≥ 0.85 | Immediate `escalate` — stop-line recommendation. |
| `food_safety` | < 0.85 | Immediate `escalate` with low-confidence note — human must verify. |

---

## Relationships

| Relationship | Cardinality |
|---|---|
| `products` → `customer_specs` | 1:N (one SKU, many customer contracts) |
| `customers` → `customer_specs` | 1:N (one customer, many SKU contracts) |
| `products` → `batches` | 1:N |
| `customers` → `batches` | 1:N |
| `batches` → `qc_results` | 1:N (one batch, many defect events) |
| `batches` → `decision_log` | 1:N (one batch, many agent decisions) |

---

## Common query patterns

```python
# 1 — Check if a batch has breached its SLA
db.execute("""
    SELECT CASE WHEN (1.0 * b.defect_qty / b.produced_qty) >= cs.max_defect_pct
                THEN 1 ELSE 0 END AS sla_breached
    FROM batches b
    JOIN customer_specs cs ON cs.customer_id = b.customer_id AND cs.sku_id = b.sku_id
    WHERE b.batch_id = ?
""", (batch_id,)).fetchone()

# 2 — Recent defect pattern (last 10 min)
db.execute("""
    SELECT defect_type, COUNT(*) AS n
    FROM qc_results
    WHERE batch_id = ? AND timestamp >= datetime('now', '-10 minutes')
    GROUP BY defect_type ORDER BY n DESC
""", (batch_id,)).fetchall()
```

See `/data/queries.sql` for the full set of 11 named queries.
