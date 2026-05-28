-- FGF Sentinel — SQLite schema
-- Run via init_db() on app boot; idempotent (CREATE TABLE IF NOT EXISTS).

PRAGMA foreign_keys = ON;

-- ── products ─────────────────────────────────────────────────────────────────
-- Reference data. One row per SKU. Never changes during a shift.
-- Seeded with 6 SKUs: English muffin (×2), naan, bagel, flatbread, bun.
CREATE TABLE IF NOT EXISTS products (
    sku_id              TEXT    PRIMARY KEY,        -- e.g. SKU-001
    name                TEXT    NOT NULL,
    category            TEXT    NOT NULL,           -- muffin | bagel | naan | flatbread | bun
    shape               TEXT    NOT NULL,           -- round | oval | rectangular | square | irregular
    weight_target_g     REAL    NOT NULL,
    weight_tolerance_g  REAL    NOT NULL,
    pack_format         TEXT    NOT NULL,           -- 6-pack | 12-pack | 24-pack | bulk-tray | single
    ingredients         TEXT    NOT NULL,           -- JSON array
    line                TEXT    NOT NULL,           -- JSON array of line names
    customers           TEXT    NOT NULL,           -- JSON array of customer names
    users_involved      TEXT    NOT NULL,           -- JSON array of usernames
    production_desc     TEXT    NOT NULL,
    daily_production_qty INTEGER NOT NULL,
    price_per_unit_cad  REAL    NOT NULL            -- unit price in CAD
);

-- ── customers ────────────────────────────────────────────────────────────────
-- Reference data. One row per customer account.
CREATE TABLE IF NOT EXISTS customers (
    customer_id   TEXT PRIMARY KEY,               -- e.g. CUST-001
    name          TEXT NOT NULL,
    type          TEXT NOT NULL,                  -- retail | foodservice | wholesale
    products      TEXT NOT NULL DEFAULT '[]',     -- JSON array of sku_ids
    location      TEXT NOT NULL,                  -- city / region
    importance    TEXT NOT NULL DEFAULT 'mid'
                  CHECK(importance IN ('high','mid','low'))
);

-- ── customer_specs ───────────────────────────────────────────────────────────
-- Contract table. One row per customer × SKU. Most important table for agent decisions.
CREATE TABLE IF NOT EXISTS customer_specs (
    spec_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    sku_id           TEXT NOT NULL REFERENCES products(sku_id),
    max_defect_pct   REAL NOT NULL,               -- e.g. 0.05 = 5% SLA threshold
    repack_approved  INTEGER NOT NULL DEFAULT 0,  -- 1 = repack into alt format allowed
    b_grade_approved INTEGER NOT NULL DEFAULT 0,  -- 1 = B-grade routing allowed
    UNIQUE(customer_id, sku_id)
);

-- ── batches ──────────────────────────────────────────────────────────────────
-- Live ledger. One row per active production run. Updates every CV event.
-- Core metric: ROUND(100.0 * defect_qty / produced_qty, 2) vs max_defect_pct * 100
CREATE TABLE IF NOT EXISTS batches (
    batch_id            TEXT PRIMARY KEY,          -- e.g. BATCH-001
    sku_id              TEXT NOT NULL REFERENCES products(sku_id),
    customer_id         TEXT NOT NULL REFERENCES customers(customer_id),
    line_id             TEXT NOT NULL,             -- LINE-1 | LINE-2 | LINE-3
    target_qty          INTEGER NOT NULL,
    produced_qty        INTEGER NOT NULL DEFAULT 0,
    defect_qty          INTEGER NOT NULL DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'in_progress',  -- in_progress | at_risk | in_recovery | completed | failed
    started_at          TEXT NOT NULL,             -- ISO 8601
    expected_completion TEXT NOT NULL              -- ISO 8601
);

-- ── qc_results ───────────────────────────────────────────────────────────────
-- Append-only. One row per defect event from the CV camera. Never updated.
CREATE TABLE IF NOT EXISTS qc_results (
    result_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id         TEXT NOT NULL REFERENCES batches(batch_id),
    sku_id           TEXT NOT NULL REFERENCES products(sku_id),  -- denormalised for fast per-SKU queries
    timestamp        TEXT NOT NULL,               -- ISO 8601
    defect_type      TEXT NOT NULL,               -- crack | burn_mark | shape_variance | size_out_of_spec | contamination | missing_topping | underbaked
    severity         TEXT NOT NULL,               -- cosmetic | functional | food_safety
    confidence_score REAL NOT NULL                -- 0.0–1.0 CV model confidence
);

-- ── decision_log ─────────────────────────────────────────────────────────────
-- Append-only. Every agent recommendation recorded with full reasoning.
-- Human overrides are new rows, never edits to existing rows.
CREATE TABLE IF NOT EXISTS decision_log (
    decision_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id           TEXT NOT NULL REFERENCES batches(batch_id),
    recommended_action TEXT NOT NULL,             -- continue | warn | repack | route_b_grade | extend_run | escalate | scrap
    reasoning          TEXT NOT NULL,             -- plain-language explanation for QA review
    status             TEXT NOT NULL DEFAULT 'pending',  -- pending | accepted | overridden | expired
    created_at         TEXT NOT NULL              -- ISO 8601
);

-- ── users ────────────────────────────────────────────────────────────────────
-- Plant staff. Used for Involved People, Notify tab, and login (decorative).
CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    role         TEXT    NOT NULL,
    username     TEXT    NOT NULL UNIQUE,
    password     TEXT    NOT NULL,
    availability TEXT    NOT NULL DEFAULT 'online'
                         CHECK(availability IN ('online','busy','offline')),
    line_id      TEXT,                              -- NULL = not line-assigned (e.g. plant manager)
    location     TEXT,                              -- e.g. 'Zone 3 — Oven', 'Control Room'
    email        TEXT    NOT NULL UNIQUE
);

-- ── dist_actions ─────────────────────────────────────────────────────────────
-- Distributor-facing recommended actions per problem. Powers Distributor Detail — Action Tab.
CREATE TABLE IF NOT EXISTS dist_actions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    work       TEXT    NOT NULL,
    quality    TEXT    NOT NULL DEFAULT 'semigood'
               CHECK(quality IN ('good','semigood','bad'))
);

-- ── involved_customers ───────────────────────────────────────────────────────
-- One row per customer per problem. Powers Distributor Detail — Involved People.
CREATE TABLE IF NOT EXISTS involved_customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    deadline   TEXT    NOT NULL,   -- ISO 8601 date
    station    TEXT    NOT NULL,
    priority   TEXT    NOT NULL DEFAULT 'mid'
               CHECK(priority IN ('high','mid','low'))
);

-- ── notify_people ────────────────────────────────────────────────────────────
-- One row per user per problem. Powers the Line Detail — Notify tab.
CREATE TABLE IF NOT EXISTS notify_people (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id     TEXT    NOT NULL REFERENCES problems(problem_id),
    name           TEXT    NOT NULL,
    role           TEXT    NOT NULL,
    availability   TEXT    NOT NULL,
    responsibility TEXT    NOT NULL DEFAULT 'secondary'
                   CHECK(responsibility IN ('oncall','primary','secondary'))
);

-- ── actions ──────────────────────────────────────────────────────────────────
-- Recommended actions per problem. Powers the Line Detail — Action Tab.
CREATE TABLE IF NOT EXISTS actions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    work       TEXT    NOT NULL,
    quality    TEXT    NOT NULL DEFAULT 'semigood'
               CHECK(quality IN ('good','semigood','bad'))
);

-- ── involved_people ──────────────────────────────────────────────────────────
-- One row per user per problem. Powers the Line Detail — Involved People tab.
CREATE TABLE IF NOT EXISTS involved_people (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    role       TEXT    NOT NULL,
    station    TEXT,
    priority   TEXT    NOT NULL DEFAULT 'mid'
               CHECK(priority IN ('high','mid','low'))
);

-- ── line_status ──────────────────────────────────────────────────────────────
-- One row per production line. Status is 'need_action' when any open/in_progress
-- problem exists for that line; 'safe' otherwise.
CREATE TABLE IF NOT EXISTS line_status (
    line_id TEXT PRIMARY KEY,
    status  TEXT NOT NULL DEFAULT 'safe'
            CHECK(status IN ('safe','need_action'))
);

-- ── problems ─────────────────────────────────────────────────────────────────
-- Active quality incidents on the production floor. One row per open issue.
CREATE TABLE IF NOT EXISTS problems (
    problem_id   TEXT    PRIMARY KEY,              -- e.g. PROB-001
    sku_id       TEXT    NOT NULL REFERENCES products(sku_id),
    product_name TEXT    NOT NULL,                 -- denormalised for fast reads
    users        TEXT    NOT NULL,                 -- JSON array of user IDs (integers)
    line_id      TEXT    NOT NULL,                 -- LINE-1 … LINE-7
    description  TEXT    NOT NULL,
    customers    TEXT    NOT NULL,                 -- JSON array of customer_ids
    status       TEXT    NOT NULL DEFAULT 'open'
                         CHECK(status IN ('open','in_progress','resolved')),
    created_at   TEXT    NOT NULL                  -- ISO 8601
);

-- ── indexes ──────────────────────────────────────────────────────────────────
-- Speed up the queries the agent and dashboard run most often.
CREATE INDEX IF NOT EXISTS idx_qc_batch_ts    ON qc_results(batch_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_qc_severity    ON qc_results(severity, timestamp);
CREATE INDEX IF NOT EXISTS idx_batch_status   ON batches(status);
CREATE INDEX IF NOT EXISTS idx_decision_batch ON decision_log(batch_id, created_at);
