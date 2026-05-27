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
