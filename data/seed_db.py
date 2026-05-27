import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "sentinel.db")
db = sqlite3.connect(DB_PATH)
cur = db.cursor()

# ── SCHEMA ──────────────────────────────────────────────────────────────────

cur.executescript("""
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS products (
    sku_id              TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    shape               TEXT NOT NULL,
    weight_target_g     REAL NOT NULL,
    weight_tolerance_g  REAL NOT NULL,
    pack_format         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id   TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    type          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS customer_specs (
    spec_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    sku_id           TEXT NOT NULL REFERENCES products(sku_id),
    max_defect_pct   REAL NOT NULL,
    repack_approved  INTEGER NOT NULL DEFAULT 0,
    b_grade_approved INTEGER NOT NULL DEFAULT 0,
    UNIQUE(customer_id, sku_id)
);

CREATE TABLE IF NOT EXISTS batches (
    batch_id            TEXT PRIMARY KEY,
    sku_id              TEXT NOT NULL REFERENCES products(sku_id),
    customer_id         TEXT NOT NULL REFERENCES customers(customer_id),
    line_id             TEXT NOT NULL,
    target_qty          INTEGER NOT NULL,
    produced_qty        INTEGER NOT NULL DEFAULT 0,
    defect_qty          INTEGER NOT NULL DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'in_progress',
    started_at          TEXT NOT NULL,
    expected_completion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS qc_results (
    result_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id         TEXT NOT NULL REFERENCES batches(batch_id),
    sku_id           TEXT NOT NULL REFERENCES products(sku_id),
    timestamp        TEXT NOT NULL,
    defect_type      TEXT NOT NULL,
    severity         TEXT NOT NULL,
    confidence_score REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS decision_log (
    decision_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id           TEXT NOT NULL REFERENCES batches(batch_id),
    recommended_action TEXT NOT NULL,
    reasoning          TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'pending',
    created_at         TEXT NOT NULL
);
""")

# ── SEED: PRODUCTS ───────────────────────────────────────────────────────────

products = [
    ("SKU-001", "Classic English Muffin",     "muffin",    "round",       57.0, 3.0,  "6-pack"),
    ("SKU-002", "Whole Wheat English Muffin",  "muffin",    "round",       59.0, 3.0,  "6-pack"),
    ("SKU-003", "Garlic Naan Large",           "naan",      "oval",        90.0, 5.0,  "bulk-tray"),
    ("SKU-004", "Mini Sesame Bagel",           "bagel",     "round",       45.0, 2.5,  "12-pack"),
    ("SKU-005", "Sourdough Flatbread",         "flatbread", "rectangular", 80.0, 4.0,  "24-pack"),
    ("SKU-006", "Brioche Slider Bun",          "bun",       "round",       40.0, 2.0,  "12-pack"),
]
cur.executemany("INSERT OR IGNORE INTO products VALUES (?,?,?,?,?,?,?)", products)

# ── SEED: CUSTOMERS ──────────────────────────────────────────────────────────

customers = [
    ("CUST-001", "Loblaws",        "retail"),
    ("CUST-002", "Tim Hortons",    "foodservice"),
    ("CUST-003", "Metro",          "retail"),
    ("CUST-004", "Sobeys",         "retail"),
    ("CUST-005", "Bulk Barn",      "wholesale"),
    ("CUST-006", "Second Harvest", "wholesale"),
]
cur.executemany("INSERT OR IGNORE INTO customers VALUES (?,?,?)", customers)

# ── SEED: CUSTOMER SPECS ──────────────────────────────────────────────────────
# (customer_id, sku_id, max_defect_pct, repack_approved, b_grade_approved)

specs = [
    # Loblaws — tight tolerance, no B-grade
    ("CUST-001", "SKU-001", 0.04, 1, 0),
    ("CUST-001", "SKU-002", 0.04, 1, 0),
    ("CUST-001", "SKU-004", 0.03, 0, 0),
    # Tim Hortons — foodservice, more forgiving
    ("CUST-002", "SKU-003", 0.10, 1, 1),
    ("CUST-002", "SKU-006", 0.08, 1, 1),
    # Metro — mid tolerance
    ("CUST-003", "SKU-001", 0.06, 1, 0),
    ("CUST-003", "SKU-005", 0.07, 1, 1),
    # Sobeys
    ("CUST-004", "SKU-002", 0.05, 1, 0),
    ("CUST-004", "SKU-004", 0.05, 1, 0),
    # Bulk Barn — accepts B-grade
    ("CUST-005", "SKU-003", 0.12, 1, 1),
    ("CUST-005", "SKU-005", 0.10, 1, 1),
    # Second Harvest — food bank, very flexible
    ("CUST-006", "SKU-001", 0.20, 1, 1),
    ("CUST-006", "SKU-006", 0.18, 1, 1),
]
cur.executemany(
    "INSERT OR IGNORE INTO customer_specs(customer_id,sku_id,max_defect_pct,repack_approved,b_grade_approved) VALUES (?,?,?,?,?)",
    specs,
)
