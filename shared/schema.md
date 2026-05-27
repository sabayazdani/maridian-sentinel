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
