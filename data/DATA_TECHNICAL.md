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
