-- FGF Sentinel — SQLite schema
-- Run via init_db() on app boot; idempotent (CREATE TABLE IF NOT EXISTS).

PRAGMA foreign_keys = ON;

-- ── products ─────────────────────────────────────────────────────────────────
-- Reference data. One row per SKU. Never changes during a shift.
CREATE TABLE IF NOT EXISTS products (
    sku_id              TEXT PRIMARY KEY,          -- e.g. SKU-001
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,             -- muffin | bagel | naan | flatbread | bun
    shape               TEXT NOT NULL,             -- round | oval | rectangular | square | irregular
    weight_target_g     REAL NOT NULL,
    weight_tolerance_g  REAL NOT NULL,
    pack_format         TEXT NOT NULL              -- 6-pack | 12-pack | 24-pack | bulk-tray | single
);

-- ── customers ────────────────────────────────────────────────────────────────
-- Reference data. One row per customer account.
CREATE TABLE IF NOT EXISTS customers (
    customer_id   TEXT PRIMARY KEY,               -- e.g. CUST-001
    name          TEXT NOT NULL,
    type          TEXT NOT NULL                   -- retail | foodservice | wholesale
);
