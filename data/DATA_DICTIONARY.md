# FGF Sentinel — Data Dictionary

Full column-level documentation for all 6 tables.
For a high-level overview, see [`DATA_OVERVIEW.md`](./DATA_OVERVIEW.md).

---

## Table of contents

1. [products](#1-products)
2. [customers](#2-customers)
3. [customer_specs](#3-customer_specs)
4. [batches](#4-batches)
5. [qc_results](#5-qc_results)
6. [decision_log](#6-decision_log)

---

## 1. `products`

One row per SKU. Describes what the product physically is. Read-only during a shift.

| Column | Type | Required | Description |
|---|---|---|---|
| `sku_id` | TEXT | PK | Unique identifier. Format: `SKU-001` … `SKU-006`. Never reassigned. |
| `name` | TEXT | YES | Human-readable name. Examples: `"Classic English Muffin"`, `"Garlic Naan Large"`, `"Mini Sesame Bagel"` |
| `category` | TEXT | YES | Broad product family. **Allowed:** `bread` · `muffin` · `bagel` · `naan` · `flatbread` · `bun` |
| `shape` | TEXT | YES | Physical shape off the line. **Allowed:** `round` · `oval` · `rectangular` · `square` · `irregular` |
| `weight_target_g` | REAL | YES | Intended weight per unit in grams. Example: `57.0` for a standard English muffin. |
| `weight_tolerance_g` | REAL | YES | Acceptable ± deviation in grams. A value of `3.0` means 54g–60g is acceptable. |
| `pack_format` | TEXT | YES | Shipment packaging. **Allowed:** `6-pack` · `12-pack` · `24-pack` · `bulk-tray` · `single` |

---

## 2. `customers`

One row per customer account. Quality-contract detail lives in `customer_specs`.

| Column | Type | Required | Description |
|---|---|---|---|
| `customer_id` | TEXT | PK | Format: `CUST-001` … `CUST-006` |
| `name` | TEXT | YES | `"Loblaws"` · `"Tim Hortons"` · `"Metro Inc"` · `"Sobeys"` · `"Bulk Barn"` · `"Second Harvest"` |
| `type` | TEXT | YES | Channel type. **Allowed:** `retail` (grocery — highest spec) · `foodservice` (restaurants — medium) · `wholesale` (distributors, food banks — lowest spec) |

---

## 3. `customer_specs`

**The most important table for the agent's decision logic.** One row per customer–SKU combination. Encodes exactly what each customer will and will not accept for each product.

| Column | Type | Required | Description |
|---|---|---|---|
| `spec_id` | INTEGER | PK | Auto-increment |
| `customer_id` | TEXT | FK | References `customers.customer_id` |
| `sku_id` | TEXT | FK | References `products.sku_id` |
| `max_defect_pct` | REAL | YES | Maximum acceptable defect rate as a decimal. **Examples:** `0.02` = 2% (strict retail), `0.10` = 10% (lenient foodservice). When `batches.defect_qty / batches.produced_qty >= this value`, the recovery flow fires. |
| `repack_approved` | INTEGER | YES | `1` = repacking into an alternate format is contractually permitted. `0` = cannot recommend repack without human escalation. |
| `b_grade_approved` | INTEGER | YES | `1` = B-grade routing (cosmetically imperfect product at a discount) is allowed. Food banks: almost always `1`. Retail chains: almost always `0`. |

UNIQUE constraint on `(customer_id, sku_id)`.

**Threshold ranges in seed data:**

| Customer type | max_defect_pct | repack | b_grade |
|---|---|---|---|
| Retail (Loblaws, Metro, Sobeys) | 3–6% | mostly yes | no |
| Foodservice (Tim Hortons) | 8–10% | yes | yes |
| Wholesale (Bulk Barn) | 10–12% | yes | yes |
| Food bank (Second Harvest) | 18–20% | yes | yes |

---

## 4. `batches`

One row per active production run. **The table the agent watches most closely.** The ratio `defect_qty / produced_qty` is computed at query time and compared against the customer's `max_defect_pct`.

| Column | Type | Required | Description |
|---|---|---|---|
| `batch_id` | TEXT | PK | Format: `BATCH-001` … |
| `sku_id` | TEXT | FK | References `products.sku_id` — what product is being made |
| `customer_id` | TEXT | FK | References `customers.customer_id` — determines which spec row to look up |
| `line_id` | TEXT | YES | Which production line. **Examples:** `"LINE-1"`, `"LINE-2"`, `"LINE-3"` |
| `target_qty` | INTEGER | YES | Total units planned for this batch. Fixed at batch start. |
| `produced_qty` | INTEGER | YES | Units produced so far. Increments with every CV event. |
| `defect_qty` | INTEGER | YES | Cumulative defective units. The ratio `defect_qty / produced_qty` is the core metric. |
| `status` | TEXT | YES | **Allowed:** `in_progress` · `at_risk` · `in_recovery` · `completed` · `failed` |
| `started_at` | TEXT | YES | ISO 8601 datetime |
| `expected_completion` | TEXT | YES | ISO 8601 datetime |

---

## 5. `qc_results`

Append-only. One row per defect event detected by the CV system. **Sentinel does not do the detecting** — this table is the handoff point.

| Column | Type | Required | Description |
|---|---|---|---|
| `result_id` | INTEGER | PK | Auto-increment |
| `batch_id` | TEXT | FK | References `batches.batch_id` |
| `sku_id` | TEXT | FK | Redundant with batch SKU — stored for faster per-SKU aggregates without joining through `batches` |
| `timestamp` | TEXT | YES | ISO 8601. Used for pattern detection: three of the same defect type in 5 minutes = line signal. |
| `defect_type` | TEXT | YES | **Allowed:** `crack` · `burn_mark` · `shape_variance` · `size_out_of_spec` · `contamination` · `missing_topping` · `underbaked` |
| `severity` | TEXT | YES | **Allowed:** `cosmetic` (visually imperfect, saleable as B-grade) · `functional` (fails intended use) · `food_safety` (potential health risk — triggers immediate escalation) |
| `confidence_score` | REAL | YES | CV model confidence, `0.0–1.0`. Controls auto-act vs escalate. `food_safety` at ≥ 0.85 = auto-escalate; < 0.85 = escalate with low-confidence note. |

---

## 6. `decision_log`

Append-only. Every agent recommendation with full reasoning. Human overrides are **new rows**, never edits to existing rows.

| Column | Type | Required | Description |
|---|---|---|---|
| `decision_id` | INTEGER | PK | Auto-increment |
| `batch_id` | TEXT | FK | References `batches.batch_id` |
| `recommended_action` | TEXT | YES | **Allowed:** `continue` · `warn` · `repack` · `route_b_grade` · `extend_run` · `escalate` · `scrap` |
| `reasoning` | TEXT | YES | Plain-language explanation for QA review. Example: `"Batch BATCH-003 has reached 4.0% defect rate against Loblaws spec of 3.0%. Two food_safety contamination events detected — immediate escalation required."` |
| `status` | TEXT | YES | **Allowed:** `pending` · `accepted` · `overridden` · `expired` |
| `created_at` | TEXT | YES | ISO 8601. Used for agent response-time metrics. |

---

## Severity × action reference

How `qc_results.severity` and `qc_results.confidence_score` together influence `decision_log.recommended_action`.

| Severity | Confidence | Default agent behaviour |
|---|---|---|
| `cosmetic` | any | Accumulate in batch count. Act only if `max_defect_pct` is breached. |
| `functional` | ≥ 0.80 | Accumulate. Flag to supervisor if 3+ same type in 10 minutes. |
| `functional` | < 0.80 | Log and flag for human spot-check. Do not auto-act. |
| `food_safety` | ≥ 0.85 | Immediate `escalate` — stop-line recommendation sent. |
| `food_safety` | < 0.85 | Immediate `escalate` with note that confidence is low — human must verify. |

---

*Last updated: May 2026 · FGF Sentinel Hackathon Team — Bahar (Data)*
