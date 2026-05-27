"""Rebuild sentinel.db from scratch with all seed data.

Run: python data/seed_db.py  (or pnpm seed from repo root)
Safe to re-run — clears qc_results and decision_log before reinserting,
fixed random.seed(42) for reproducibility.
"""

import os
import random
import sqlite3
from datetime import datetime, timedelta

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

# ── SEED: PRODUCTS (6 SKUs) ──────────────────────────────────────────────────

products = [
    ("SKU-001", "Classic English Muffin",     "muffin",    "round",       57.0, 3.0,  "6-pack"),
    ("SKU-002", "Whole Wheat English Muffin",  "muffin",    "round",       59.0, 3.0,  "6-pack"),
    ("SKU-003", "Garlic Naan Large",           "naan",      "oval",        90.0, 5.0,  "bulk-tray"),
    ("SKU-004", "Mini Sesame Bagel",           "bagel",     "round",       45.0, 2.5,  "12-pack"),
    ("SKU-005", "Sourdough Flatbread",         "flatbread", "rectangular", 80.0, 4.0,  "24-pack"),
    ("SKU-006", "Brioche Slider Bun",          "bun",       "round",       40.0, 2.0,  "12-pack"),
]
cur.executemany("INSERT OR IGNORE INTO products VALUES (?,?,?,?,?,?,?)", products)

# ── SEED: CUSTOMERS (6 accounts) ─────────────────────────────────────────────

customers = [
    ("CUST-001", "Loblaws",        "retail"),
    ("CUST-002", "Tim Hortons",    "foodservice"),
    ("CUST-003", "Metro",          "retail"),
    ("CUST-004", "Sobeys",         "retail"),
    ("CUST-005", "Bulk Barn",      "wholesale"),
    ("CUST-006", "Second Harvest", "wholesale"),
]
cur.executemany("INSERT OR IGNORE INTO customers VALUES (?,?,?)", customers)

# ── SEED: CUSTOMER SPECS (13 rows, one per customer×SKU) ─────────────────────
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

# ── SEED: BATCHES + QC RESULTS + DECISIONS ────────────────────────────────────

# Clear append-only tables so re-runs stay idempotent
cur.executescript("""
DELETE FROM decision_log;
DELETE FROM qc_results;
""")

random.seed(42)  # fixed seed = deterministic DB every run
base_time = datetime(2026, 5, 27, 6, 0, 0)  # 6am shift start

def fmt(dt):
    return dt.isoformat(sep="T", timespec="seconds")

severity_map = {
    "crack":            "functional",
    "burn_mark":        "functional",
    "shape_variance":   "cosmetic",
    "size_out_of_spec": "cosmetic",
    "contamination":    "food_safety",
    "missing_topping":  "cosmetic",
    "underbaked":       "functional",
}

# --- Scenario 1: NORMAL shift on Line 1 (Loblaws English Muffins) ---
# Defect rate 3.4% — under the 4.0% SLA. Agent monitoring, no action needed.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-001','SKU-001','CUST-001','LINE-1',
    2400,2100,72,'in_progress',?,?)""",
    (fmt(base_time), fmt(base_time + timedelta(hours=4))))

for i in range(72):
    t = base_time + timedelta(minutes=random.randint(1, 130))
    dt = random.choices(["shape_variance", "size_out_of_spec", "crack"], weights=[50, 35, 15])[0]
    cur.execute(
        "INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-001", "SKU-001", fmt(t), dt, severity_map[dt], round(random.uniform(0.78, 0.97), 2)),
    )

# --- Scenario 2: PATTERN EMERGING on Line 2 (Tim Hortons Naan) ---
# Burn marks climbing to 9% toward the 10% SLA. Agent flags supervisor.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-002','SKU-003','CUST-002','LINE-2',
    1800,900,81,'in_progress',?,?)""",
    (fmt(base_time + timedelta(hours=1)), fmt(base_time + timedelta(hours=5))))

for i in range(81):
    t = base_time + timedelta(hours=1, minutes=random.randint(1, 90))
    dt = random.choices(["burn_mark", "shape_variance", "crack"], weights=[55, 30, 15])[0]
    cur.execute(
        "INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-002", "SKU-003", fmt(t), dt, severity_map[dt], round(random.uniform(0.72, 0.95), 2)),
    )

cur.execute("""INSERT INTO decision_log(batch_id,recommended_action,reasoning,status,created_at) VALUES (
    'BATCH-002','trigger_line_action',
    'Burn mark defect rate on LINE-2 has climbed to 8.9% over the last 45 min, approaching CUST-002 SLA threshold of 10.0%. Pattern suggests oven temperature drift. Triggering line action: supervisor inspection of oven zone 2.',
    'pending',?)""", (fmt(base_time + timedelta(hours=2, minutes=15)),))

# --- Scenario 3: BATCH IN JEOPARDY on Line 3 (Loblaws Mini Bagels) ---
# 2 food_safety contamination events + overall defect rate over Loblaws 3% SLA.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-003','SKU-004','CUST-001','LINE-3',
    3000,1400,56,'in_progress',?,?)""",
    (fmt(base_time + timedelta(hours=2)), fmt(base_time + timedelta(hours=6))))

for i in range(56):
    t = base_time + timedelta(hours=2, minutes=random.randint(1, 80))
    dt = random.choices(["size_out_of_spec", "shape_variance", "crack", "burn_mark"], weights=[40, 30, 20, 10])[0]
    cur.execute(
        "INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-003", "SKU-004", fmt(t), dt, severity_map[dt], round(random.uniform(0.80, 0.98), 2)),
    )

# 2 food_safety hits — triggers immediate escalation
for i in range(2):
    t = base_time + timedelta(hours=2, minutes=random.randint(40, 80))
    cur.execute(
        "INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-003", "SKU-004", fmt(t), "contamination", "food_safety", round(random.uniform(0.88, 0.97), 2)),
    )

cur.execute("""INSERT INTO decision_log(batch_id,recommended_action,reasoning,status,created_at) VALUES (
    'BATCH-003','escalate',
    'CRITICAL: 2 food_safety contamination events detected on BATCH-003 (LINE-3, SKU-004 for CUST-001 Loblaws) within the last 40 min. Overall defect rate is 4.0%, exceeding Loblaws 3.0% SLA limit. Contamination requires immediate line stop and supervisor review.',
    'accepted',?)""", (fmt(base_time + timedelta(hours=3, minutes=5)),))

# --- Scenario 4: COMPLETED batch (Metro Flatbread) ---
# Finished at 5.2% over Metro's 5% SLA. Agent recommended repack; accepted.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-004','SKU-005','CUST-003','LINE-1',
    1200,1200,62,'completed',?,?)""",
    (fmt(base_time - timedelta(hours=3)), fmt(base_time)))

for i in range(62):
    t = base_time - timedelta(hours=3) + timedelta(minutes=random.randint(1, 170))
    dt = random.choices(["shape_variance", "size_out_of_spec", "crack"], weights=[60, 30, 10])[0]
    cur.execute(
        "INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-004", "SKU-005", fmt(t), dt, severity_map[dt], round(random.uniform(0.75, 0.96), 2)),
    )

cur.execute("""INSERT INTO decision_log(batch_id,recommended_action,reasoning,status,created_at) VALUES (
    'BATCH-004','repack',
    'BATCH-004 completed with 5.2% defect rate, exceeding CUST-003 Metro SLA threshold of 5.0% by a small margin. Defects are cosmetic only (shape variance). Metro spec allows repack. Recommend segregating 62 non-conforming units for repack before shipment.',
    'accepted',?)""", (fmt(base_time - timedelta(hours=1)),))

db.commit()
db.close()
print("✅ sentinel.db created successfully")

# ── SANITY CHECK ─────────────────────────────────────────────────────────────
db2 = sqlite3.connect(DB_PATH)
db2.row_factory = sqlite3.Row
for table in ["products", "customers", "customer_specs", "batches", "qc_results", "decision_log"]:
    count = db2.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table:<20} {count:>3} rows")
db2.close()
