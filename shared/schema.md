# FGF Sentinel — Database Schema

Source of truth for the SQLite schema used by `/api`. Six tables across two roles: reference data (read-only) and operational data (live + append-only).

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
