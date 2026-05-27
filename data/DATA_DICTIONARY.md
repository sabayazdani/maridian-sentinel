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
