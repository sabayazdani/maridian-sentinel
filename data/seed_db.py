"""Rebuild sentinel.db from scratch with all seed data.

Run: python data/seed_db.py  (or pnpm seed from repo root)
Safe to re-run — clears qc_results and decision_log before reinserting,
fixed random.seed(42) for reproducibility.
"""

import json
import os
import random
import sqlite3
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "sentinel.db")
db = sqlite3.connect(DB_PATH)
cur = db.cursor()

# ── SCHEMA ──────────────────────────────────────────────────────────────────

cur.executescript("""
PRAGMA foreign_keys = OFF;

-- Drop in reverse FK dependency order so re-runs always start clean
DROP TABLE IF EXISTS decision_log;
DROP TABLE IF EXISTS qc_results;
DROP TABLE IF EXISTS customer_specs;
DROP TABLE IF EXISTS batches;
DROP TABLE IF EXISTS dist_actions;
DROP TABLE IF EXISTS involved_customers;
DROP TABLE IF EXISTS notify_people;
DROP TABLE IF EXISTS actions;
DROP TABLE IF EXISTS involved_people;
DROP TABLE IF EXISTS line_status;
DROP TABLE IF EXISTS problems;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS products;

PRAGMA foreign_keys = ON;

-- ── products ─────────────────────────────────────────────────────────────────
CREATE TABLE products (
    sku_id              TEXT    PRIMARY KEY,
    name                TEXT    NOT NULL,
    category            TEXT    NOT NULL,
    shape               TEXT    NOT NULL,
    weight_target_g     REAL    NOT NULL,
    weight_tolerance_g  REAL    NOT NULL,
    pack_format         TEXT    NOT NULL,
    ingredients         TEXT    NOT NULL,  -- JSON array of ingredient strings
    line                TEXT    NOT NULL,  -- JSON array of line names
    customers           TEXT    NOT NULL,  -- JSON array of customer names
    users_involved      TEXT    NOT NULL,  -- JSON array of usernames
    production_desc     TEXT    NOT NULL,  -- how the product is made
    daily_production_qty INTEGER NOT NULL, -- target units produced per day
    price_per_unit_cad  REAL    NOT NULL   -- unit price in CAD
);

-- ── customers ────────────────────────────────────────────────────────────────
CREATE TABLE customers (
    customer_id   TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    type          TEXT NOT NULL,
    products      TEXT NOT NULL DEFAULT '[]',
    location      TEXT NOT NULL,
    importance    TEXT NOT NULL DEFAULT 'mid'
                  CHECK(importance IN ('high','mid','low'))
);

-- ── customer_specs ───────────────────────────────────────────────────────────
CREATE TABLE customer_specs (
    spec_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    sku_id           TEXT NOT NULL REFERENCES products(sku_id),
    max_defect_pct   REAL NOT NULL,
    repack_approved  INTEGER NOT NULL DEFAULT 0,
    b_grade_approved INTEGER NOT NULL DEFAULT 0,
    UNIQUE(customer_id, sku_id)
);

-- ── batches ──────────────────────────────────────────────────────────────────
CREATE TABLE batches (
    batch_id            TEXT    PRIMARY KEY,
    sku_id              TEXT    NOT NULL REFERENCES products(sku_id),
    customer_id         TEXT    NOT NULL REFERENCES customers(customer_id),
    line_id             TEXT    NOT NULL,
    target_qty          INTEGER NOT NULL,
    produced_qty        INTEGER NOT NULL DEFAULT 0,
    defect_qty          INTEGER NOT NULL DEFAULT 0,
    status              TEXT    NOT NULL DEFAULT 'in_progress',
    started_at          TEXT    NOT NULL,
    expected_completion TEXT    NOT NULL
);

-- ── qc_results ───────────────────────────────────────────────────────────────
CREATE TABLE qc_results (
    result_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id         TEXT    NOT NULL REFERENCES batches(batch_id),
    sku_id           TEXT    NOT NULL REFERENCES products(sku_id),
    timestamp        TEXT    NOT NULL,
    defect_type      TEXT    NOT NULL,
    severity         TEXT    NOT NULL,
    confidence_score REAL    NOT NULL
);

-- ── decision_log ─────────────────────────────────────────────────────────────
CREATE TABLE decision_log (
    decision_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id           TEXT    NOT NULL REFERENCES batches(batch_id),
    recommended_action TEXT    NOT NULL,
    reasoning          TEXT    NOT NULL,
    status             TEXT    NOT NULL DEFAULT 'pending',
    created_at         TEXT    NOT NULL
);

-- ── users ────────────────────────────────────────────────────────────────────
CREATE TABLE users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    role         TEXT    NOT NULL,
    username     TEXT    NOT NULL UNIQUE,
    password     TEXT    NOT NULL,
    availability TEXT    NOT NULL DEFAULT 'online'
                         CHECK(availability IN ('online','busy','offline')),
    line_id      TEXT,
    location     TEXT,
    email        TEXT    NOT NULL UNIQUE
);

-- ── dist_actions ─────────────────────────────────────────────────────────────
CREATE TABLE dist_actions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    work       TEXT    NOT NULL,
    quality    TEXT    NOT NULL DEFAULT 'semigood'
               CHECK(quality IN ('good','semigood','bad'))
);

-- ── involved_customers ───────────────────────────────────────────────────────
CREATE TABLE involved_customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    deadline   TEXT    NOT NULL,   -- ISO 8601 date
    station    TEXT    NOT NULL,
    priority   TEXT    NOT NULL DEFAULT 'mid'
               CHECK(priority IN ('high','mid','low'))
);

-- ── notify_people ────────────────────────────────────────────────────────────
CREATE TABLE notify_people (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id     TEXT    NOT NULL REFERENCES problems(problem_id),
    name           TEXT    NOT NULL,
    role           TEXT    NOT NULL,
    availability   TEXT    NOT NULL,
    responsibility TEXT    NOT NULL DEFAULT 'secondary'
                   CHECK(responsibility IN ('oncall','primary','secondary'))
);

-- ── actions ──────────────────────────────────────────────────────────────────
CREATE TABLE actions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    work       TEXT    NOT NULL,
    quality    TEXT    NOT NULL DEFAULT 'semigood'
               CHECK(quality IN ('good','semigood','bad'))
);

-- ── involved_people ──────────────────────────────────────────────────────────
CREATE TABLE involved_people (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT    NOT NULL REFERENCES problems(problem_id),
    name       TEXT    NOT NULL,
    role       TEXT    NOT NULL,
    station    TEXT,
    priority   TEXT    NOT NULL DEFAULT 'mid'
               CHECK(priority IN ('high','mid','low'))
);

-- ── line_status ──────────────────────────────────────────────────────────────
CREATE TABLE line_status (
    line_id TEXT PRIMARY KEY,
    status  TEXT NOT NULL DEFAULT 'safe'
            CHECK(status IN ('safe','need_action'))
);

-- ── problems ─────────────────────────────────────────────────────────────────
CREATE TABLE problems (
    problem_id   TEXT    PRIMARY KEY,
    sku_id       TEXT    NOT NULL REFERENCES products(sku_id),
    product_name TEXT    NOT NULL,
    users        TEXT    NOT NULL,   -- JSON array of user IDs (integers)
    line_id      TEXT    NOT NULL,
    description  TEXT    NOT NULL,
    customers    TEXT    NOT NULL,   -- JSON array of customer_ids
    status       TEXT    NOT NULL DEFAULT 'open'
                         CHECK(status IN ('open','in_progress','resolved')),
    created_at   TEXT    NOT NULL
);

-- ── indexes ──────────────────────────────────────────────────────────────────
CREATE INDEX idx_qc_batch_ts    ON qc_results(batch_id, timestamp);
CREATE INDEX idx_qc_severity    ON qc_results(severity, timestamp);
CREATE INDEX idx_batch_status   ON batches(status);
CREATE INDEX idx_decision_batch ON decision_log(batch_id, created_at);
""")

# ── SEED: PRODUCTS (200 SKUs — FGF Brands product range) ────────────────────

LINE_USERS = {
    "LINE-1": ["nina.torres",     "ben.adeyemi",     "grace.park",     "omar.sharif",   "lily.chen"],
    "LINE-2": ["sarah.mitchell",  "james.okafor",    "priya.nair",     "carlos.mendes", "aisha.diallo"],
    "LINE-3": ["marcus.webb",     "fatima.hassan",   "ivan.petrov",    "sandra.kim",    "leo.fontaine"],
    "LINE-4": ["rachel.stone",    "david.osei",      "anna.korev",     "patrick.dunn",  "zara.ahmed"],
    "LINE-5": ["chris.nakamura",  "diana.flores",    "erik.svensson",  "tina.boateng",  "hugo.bernard"],
    "LINE-6": ["layla.mansour",   "samuel.tremblay", "nadia.volkov",   "kevin.obrien",  "yuki.tanaka"],
    "LINE-7": ["andre.dubois",    "mia.johansson",   "ben.carter",     "amara.diop",    "jake.morrison"],
}

def users_for(lines):
    u = []
    for l in lines:
        u += LINE_USERS.get(l, [])[:3]
    return list(dict.fromkeys(u))[:5]

# ── ingredient libraries ──────────────────────────────────────────────────────
ING = {
    "muffin_base":    ["Enriched wheat flour","Water","Yeast","Salt","Sugar","Canola oil","Vinegar","Cornmeal (dusting)"],
    "muffin_ww":      ["Whole wheat flour","Enriched wheat flour","Water","Yeast","Salt","Sugar","Canola oil","Wheat bran","Cornmeal (dusting)"],
    "muffin_sd":      ["Sourdough starter","Bread flour","Water","Salt","Canola oil","Cornmeal (dusting)"],
    "muffin_mg":      ["Multigrain flour blend","Water","Yeast","Salt","Sugar","Canola oil","Oats","Flaxseed","Cornmeal (dusting)"],
    "muffin_cin":     ["Enriched wheat flour","Water","Yeast","Salt","Sugar","Canola oil","Cinnamon","Raisins","Cornmeal (dusting)"],
    "muffin_honey":   ["Enriched wheat flour","Water","Yeast","Salt","Honey","Canola oil","Rolled oats","Cornmeal (dusting)"],
    "bagel_base":     ["High-gluten wheat flour","Water","Yeast","Salt","Malt syrup","Canola oil"],
    "bagel_sd":       ["High-gluten wheat flour","Sourdough starter","Water","Salt","Malt syrup"],
    "bagel_ww":       ["Whole wheat flour","High-gluten wheat flour","Water","Yeast","Salt","Malt syrup"],
    "bagel_cin":      ["High-gluten wheat flour","Water","Yeast","Salt","Malt syrup","Cinnamon","Raisins"],
    "bagel_cheese":   ["High-gluten wheat flour","Water","Yeast","Salt","Malt syrup","Cheddar cheese (shredded)"],
    "naan_base":      ["All-purpose flour","Water","Plain yogurt","Active dry yeast","Salt","Sugar","Canola oil"],
    "naan_ww":        ["Whole wheat flour","All-purpose flour","Water","Plain yogurt","Active dry yeast","Salt","Sugar"],
    "flatbread_base": ["Bread flour","Water","Salt","Olive oil","Yeast"],
    "flatbread_sd":   ["Sourdough starter","Bread flour","Water","Salt","Olive oil","Semolina (dusting)"],
    "bun_base":       ["Bread flour","Water","Yeast","Salt","Sugar","Canola oil"],
    "bun_brioche":    ["Bread flour","Whole eggs","Butter (unsalted)","Whole milk","Sugar","Salt","Active dry yeast","Egg wash"],
    "bun_pretzel":    ["Bread flour","Water","Yeast","Salt","Baking soda (bath)","Coarse salt (topping)"],
    "bun_potato":     ["Bread flour","Mashed potato flakes","Water","Yeast","Salt","Sugar","Butter"],
    "wrap_base":      ["Enriched wheat flour","Water","Canola oil","Salt","Baking powder"],
    "pita_base":      ["Bread flour","Water","Yeast","Salt","Olive oil"],
    "croissant_base": ["All-purpose flour","Butter (laminating)","Whole milk","Yeast","Salt","Sugar","Eggs"],
}

EXTRAS = {
    "sesame":        ["Sesame seeds (topping)"],
    "poppy":         ["Poppy seeds (topping)"],
    "garlic":        ["Garlic (minced)","Garlic powder"],
    "onion":         ["Dried onion flakes"],
    "everything":    ["Sesame seeds","Poppy seeds","Dried garlic","Dried onion","Coarse sea salt"],
    "cheese":        ["Cheddar cheese (shredded)"],
    "asiago":        ["Asiago cheese (grated)"],
    "herb":          ["Rosemary (dried)","Thyme (dried)","Oregano (dried)"],
    "blueberry":     ["Dried blueberries","Blueberry flavour"],
    "jalapeño":      ["Jalapeño (pickled, diced)","Cheddar cheese"],
    "spinach":       ["Spinach powder","Spinach (dried)"],
    "tomato":        ["Sun-dried tomato (diced)"],
    "cranberry":     ["Dried cranberries"],
    "maple":         ["Maple syrup","Maple flavour"],
    "ancient":       ["Quinoa","Amaranth","Millet","Spelt flour"],
    "flax":          ["Flaxseed (ground)","Flaxseed (whole)"],
    "oat":           ["Rolled oats","Oat flour"],
    "choc":          ["Dark chocolate chips","Cocoa powder"],
    "almond":        ["Almond paste","Sliced almonds"],
    "pumpkin":       ["Pumpkin purée","Pumpkin spice","Cinnamon"],
    "butter_garlic": ["Butter","Garlic (minced)","Cilantro (dried)"],
    "zaatar":        ["Za'atar spice blend","Olive oil","Sesame seeds"],
    "peshwari":      ["Desiccated coconut","Almonds (ground)","Sugar","Butter"],
}

def ing(base_key, *extra_keys):
    result = ING[base_key][:]
    for k in extra_keys:
        result += EXTRAS.get(k, [])
    return json.dumps(result)

# ── production descriptions by category ──────────────────────────────────────
DESC = {
    "muffin":    "Dough is mixed at 26°C for 12 minutes, portioned, proofed at 38°C for 45 minutes, and baked on a dual-sided griddle at 220°C for 8 minutes per side. Units are cooled for 20 minutes, fork-split, and packed.",
    "bagel":     "Dough is mixed 15 minutes and shaped into rings. Rings are cold-retarded at 4°C overnight, boiled in malt-water 60 seconds per side, topped, then baked at 230°C for 20 minutes. Cooled 30 minutes before packing.",
    "bagel_mini":"Dough is portioned to 45g, shaped via automated divider-rounder, boiled 45 seconds per side, seeded through a curtain coater, and baked at 210°C for 16 minutes. Cooled and multi-packed.",
    "naan":      "Dough is proofed with yogurt culture at 35°C for 1 hour, hand-stretched to oval shape, and cooked in a gas-fired tandoor at 480°C for 90 seconds. Topping/butter applied post-bake. Stacked on bulk trays.",
    "flatbread": "Dough is sheeted to 3–5mm, cut to size, docked, and baked in a deck oven at 260°C for 10 minutes with steam injection. Olive oil and toppings applied pre-bake. Cooled and sleeved.",
    "flatbread_sd":"Levain prepared 12 hours ahead. Dough bulk-fermented at 24°C for 4 hours with fold cycles, sheeted, dimpled, topped, and baked at 260°C for 10 minutes with steam. Cooled and packed.",
    "bun":       "Dough is mixed, divided, rounded, and proofed at 32°C for 60 minutes. Egg-washed and baked at 190°C for 14 minutes in a convection oven. Cooled 25 minutes before multi-packing.",
    "bun_brioche":"Enriched dough mixed 20 minutes to windowpane, chilled 8 hours at 4°C. Portioned, tray-proofed at 32°C for 90 minutes, egg-washed, baked at 190°C for 14 minutes. Cooled and tray-packed.",
    "bun_pretzel":"Dough shaped, proofed, then dipped in 1% NaOH solution for pretzel crust. Scored and baked at 220°C for 15 minutes. Salt applied immediately post-dip. Cooled and packed.",
    "wrap":      "Dough mixed without yeast, portioned and hot-pressed on a flatbread press at 200°C for 30 seconds per side. Cooled on a conveyor rack and sleeved in stacks of 8 or 10.",
    "pita":      "Dough mixed, divided, and rested 15 minutes. Sheeted to 3mm rounds, baked at 280°C for 90 seconds on a stone deck causing steam pocketing. Cooled and poly-bagged.",
    "croissant": "Dough laminated with butter through 3 book-folds to create 27 layers. Proofed at 26°C for 2.5 hours. Egg-washed and baked at 185°C for 18 minutes. Cooled on wire racks.",
}

# ── 200 product definitions ───────────────────────────────────────────────────
# Format: (name, category, shape, wt, tol, pack, ing_call, lines, customers, desc_key, qty, price)

RAW = [
    # ── ENGLISH MUFFINS (001–040) ─────────────────────────────────────────────
    ("Classic English Muffin",             "muffin","round", 57,3.0,"6-pack",   ing("muffin_base"),                  ["LINE-1","LINE-3"],["Loblaws","Metro","Second Harvest"],             "muffin",   14400,1.20),
    ("Whole Wheat English Muffin",         "muffin","round", 59,3.0,"6-pack",   ing("muffin_ww"),                    ["LINE-1","LINE-3"],["Loblaws","Metro","Sobeys"],                       "muffin",   13200,1.30),
    ("Sourdough English Muffin",           "muffin","round", 60,3.0,"6-pack",   ing("muffin_sd"),                    ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   9600, 1.45),
    ("Multigrain English Muffin",          "muffin","round", 62,3.5,"6-pack",   ing("muffin_mg"),                    ["LINE-1","LINE-3"],["Loblaws","Sobeys"],                               "muffin",   11400,1.35),
    ("Cinnamon Raisin English Muffin",     "muffin","round", 60,3.0,"6-pack",   ing("muffin_cin"),                   ["LINE-3"],        ["Loblaws","Metro","Tim Hortons"],                   "muffin",   10800,1.40),
    ("Honey Oat English Muffin",           "muffin","round", 61,3.0,"6-pack",   ing("muffin_honey","oat"),           ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   9000, 1.40),
    ("Light English Muffin",               "muffin","round", 48,2.5,"6-pack",   ing("muffin_base"),                  ["LINE-1","LINE-3"],["Loblaws","Metro"],                                "muffin",   10200,1.25),
    ("Extra Large English Muffin",         "muffin","round", 85,4.0,"4-pack",   ing("muffin_base"),                  ["LINE-1"],        ["Loblaws","Sobeys"],                                "muffin",   7200, 1.60),
    ("Mini English Muffin",                "muffin","round", 28,2.0,"12-pack",  ing("muffin_base"),                  ["LINE-3"],        ["Loblaws","Metro","Second Harvest"],                "muffin",   18000,0.75),
    ("Ancient Grain English Muffin",       "muffin","round", 62,3.5,"6-pack",   ing("muffin_mg","ancient"),          ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   8400, 1.55),
    ("Blueberry English Muffin",           "muffin","round", 60,3.0,"6-pack",   ing("muffin_base","blueberry"),      ["LINE-3"],        ["Loblaws","Metro"],                                 "muffin",   9600, 1.45),
    ("Cranberry English Muffin",           "muffin","round", 61,3.0,"6-pack",   ing("muffin_base","cranberry"),      ["LINE-3"],        ["Metro","Sobeys"],                                  "muffin",   7800, 1.45),
    ("Maple English Muffin",               "muffin","round", 60,3.0,"6-pack",   ing("muffin_base","maple"),          ["LINE-1"],        ["Loblaws","Metro"],                                 "muffin",   8400, 1.45),
    ("Flaxseed English Muffin",            "muffin","round", 63,3.5,"6-pack",   ing("muffin_ww","flax"),             ["LINE-1"],        ["Sobeys","Metro"],                                  "muffin",   7200, 1.50),
    ("Herb & Garlic English Muffin",       "muffin","round", 60,3.0,"6-pack",   ing("muffin_base","garlic","herb"),  ["LINE-3"],        ["Metro","Tim Hortons"],                             "muffin",   7200, 1.45),
    ("Double Fibre English Muffin",        "muffin","round", 62,3.5,"6-pack",   ing("muffin_ww","flax","oat"),       ["LINE-1"],        ["Loblaws","Sobeys"],                                "muffin",   8400, 1.50),
    ("Cheddar English Muffin",             "muffin","round", 62,3.0,"6-pack",   ing("muffin_base","cheese"),         ["LINE-3"],        ["Metro","Tim Hortons"],                             "muffin",   7200, 1.55),
    ("Jalapeño Cheddar English Muffin",    "muffin","round", 62,3.0,"6-pack",   ing("muffin_base","jalapeño"),       ["LINE-3"],        ["Metro","Sobeys"],                                  "muffin",   6600, 1.55),
    ("Sun-dried Tomato English Muffin",    "muffin","round", 61,3.0,"6-pack",   ing("muffin_base","tomato"),         ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   6600, 1.50),
    ("Pumpernickel English Muffin",        "muffin","round", 62,3.0,"6-pack",   ing("muffin_ww"),                    ["LINE-1"],        ["Metro","Bulk Barn"],                               "muffin",   6000, 1.40),
    ("Protein English Muffin",             "muffin","round", 65,3.5,"6-pack",   ing("muffin_mg"),                    ["LINE-1","LINE-3"],["Loblaws","Sobeys"],                               "muffin",   9000, 1.60),
    ("Spelt English Muffin",               "muffin","round", 60,3.0,"6-pack",   ing("muffin_mg","ancient"),          ["LINE-1"],        ["Metro","Bulk Barn"],                               "muffin",   6000, 1.55),
    ("Oat Bran English Muffin",            "muffin","round", 62,3.0,"6-pack",   ing("muffin_honey","oat"),           ["LINE-3"],        ["Loblaws","Sobeys"],                                "muffin",   7800, 1.45),
    ("Apple Cinnamon English Muffin",      "muffin","round", 62,3.0,"6-pack",   ing("muffin_cin","maple"),           ["LINE-3"],        ["Metro","Loblaws"],                                 "muffin",   7200, 1.45),
    ("Pumpkin Spice English Muffin",       "muffin","round", 62,3.0,"6-pack",   ing("muffin_base","pumpkin"),        ["LINE-3"],        ["Loblaws","Metro"],                                 "muffin",   6000, 1.50),
    ("Lemon Poppy English Muffin",         "muffin","round", 60,3.0,"6-pack",   ing("muffin_base","poppy"),          ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   6600, 1.45),
    ("Chocolate Chip English Muffin",      "muffin","round", 63,3.0,"6-pack",   ing("muffin_base","choc"),           ["LINE-3"],        ["Loblaws","Metro"],                                 "muffin",   7200, 1.55),
    ("Steel Cut Oat English Muffin",       "muffin","round", 64,3.5,"6-pack",   ing("muffin_honey","oat"),           ["LINE-1"],        ["Sobeys","Metro"],                                  "muffin",   7200, 1.55),
    ("Sprouted Grain English Muffin",      "muffin","round", 63,3.5,"6-pack",   ing("muffin_mg","ancient"),          ["LINE-1"],        ["Loblaws","Sobeys"],                                "muffin",   7200, 1.60),
    ("Everything Spice English Muffin",    "muffin","round", 62,3.0,"6-pack",   ing("muffin_base","everything"),     ["LINE-3"],        ["Loblaws","Metro"],                                 "muffin",   7800, 1.50),
    ("Rye English Muffin",                 "muffin","round", 60,3.0,"6-pack",   ing("muffin_ww"),                    ["LINE-1"],        ["Metro","Bulk Barn"],                               "muffin",   6000, 1.40),
    ("Cheese & Onion English Muffin",      "muffin","round", 63,3.0,"6-pack",   ing("muffin_base","cheese","onion"), ["LINE-3"],        ["Tim Hortons","Metro"],                             "muffin",   6600, 1.55),
    ("Olive & Rosemary English Muffin",    "muffin","round", 62,3.0,"6-pack",   ing("muffin_base","herb","tomato"),  ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   6000, 1.55),
    ("Quinoa English Muffin",              "muffin","round", 63,3.5,"6-pack",   ing("muffin_mg","ancient"),          ["LINE-1"],        ["Loblaws","Metro"],                                 "muffin",   6600, 1.60),
    ("Low-Sodium English Muffin",          "muffin","round", 57,3.0,"6-pack",   ing("muffin_base"),                  ["LINE-1","LINE-3"],["Loblaws","Sobeys"],                               "muffin",   8400, 1.30),
    ("Semolina English Muffin",            "muffin","round", 58,3.0,"6-pack",   ing("muffin_base"),                  ["LINE-1"],        ["Metro","Bulk Barn"],                               "muffin",   7200, 1.35),
    ("Butter English Muffin",              "muffin","round", 59,3.0,"6-pack",   ing("muffin_base","butter_garlic"),  ["LINE-3"],        ["Loblaws","Tim Hortons"],                           "muffin",   9000, 1.40),
    ("Sesame English Muffin",              "muffin","round", 60,3.0,"6-pack",   ing("muffin_base","sesame"),         ["LINE-1"],        ["Metro","Sobeys"],                                  "muffin",   7200, 1.35),
    ("12-Pack Classic English Muffin",     "muffin","round", 57,3.0,"12-pack",  ing("muffin_base"),                  ["LINE-1","LINE-3"],["Loblaws","Sobeys","Second Harvest"],              "muffin",   12000,1.10),
    ("Bulk Club English Muffin",           "muffin","round", 57,3.0,"24-pack",  ing("muffin_base"),                  ["LINE-1"],        ["Bulk Barn","Second Harvest"],                      "muffin",   9600, 0.90),

    # ── BAGELS (041–090) ──────────────────────────────────────────────────────
    ("Everything Bagel",                   "bagel","round",105,4.0,"6-pack",    ing("bagel_base","everything"),      ["LINE-2","LINE-4"],["Loblaws","Sobeys"],                               "bagel",    8640, 1.85),
    ("Plain Bagel",                        "bagel","round",105,4.0,"6-pack",    ing("bagel_base"),                   ["LINE-2","LINE-4"],["Loblaws","Metro","Sobeys"],                        "bagel",    10200,1.70),
    ("Sesame Bagel",                       "bagel","round",105,4.0,"6-pack",    ing("bagel_base","sesame"),          ["LINE-2"],        ["Loblaws","Metro"],                                 "bagel",    8400, 1.75),
    ("Poppy Seed Bagel",                   "bagel","round",105,4.0,"6-pack",    ing("bagel_base","poppy"),           ["LINE-4"],        ["Metro","Sobeys"],                                  "bagel",    7800, 1.75),
    ("Cinnamon Raisin Bagel",              "bagel","round",110,4.5,"6-pack",    ing("bagel_cin"),                    ["LINE-2"],        ["Loblaws","Metro","Tim Hortons"],                   "bagel",    8400, 1.90),
    ("Blueberry Bagel",                    "bagel","round",108,4.5,"6-pack",    ing("bagel_base","blueberry"),       ["LINE-4"],        ["Loblaws","Metro"],                                 "bagel",    7800, 1.95),
    ("Onion Bagel",                        "bagel","round",105,4.0,"6-pack",    ing("bagel_base","onion"),           ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    7200, 1.75),
    ("Whole Wheat Bagel",                  "bagel","round",108,4.5,"6-pack",    ing("bagel_ww"),                     ["LINE-2","LINE-4"],["Loblaws","Sobeys"],                               "bagel",    8400, 1.80),
    ("Multigrain Bagel",                   "bagel","round",110,4.5,"6-pack",    ing("bagel_ww","oat","flax"),        ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    7800, 1.90),
    ("Asiago Cheese Bagel",                "bagel","round",110,4.5,"6-pack",    ing("bagel_base","asiago"),          ["LINE-4"],        ["Loblaws","Metro"],                                 "bagel",    7200, 2.05),
    ("Cheddar Bagel",                      "bagel","round",110,4.5,"6-pack",    ing("bagel_base","cheese"),          ["LINE-2"],        ["Loblaws","Metro","Tim Hortons"],                   "bagel",    7200, 2.00),
    ("Montreal-Style Plain Bagel",         "bagel","round", 90,3.5,"6-pack",    ing("bagel_sd"),                    ["LINE-2"],        ["Metro","Bulk Barn"],                               "bagel",    7200, 1.90),
    ("Montreal-Style Sesame Bagel",        "bagel","round", 90,3.5,"6-pack",    ing("bagel_sd","sesame"),            ["LINE-2"],        ["Metro","Bulk Barn"],                               "bagel",    6600, 1.95),
    ("Mini Sesame Bagel",                  "bagel","round", 45,2.5,"12-pack",   ing("bagel_base","sesame"),          ["LINE-4","LINE-6"],["Loblaws","Sobeys"],                               "bagel_mini",18000,0.95),
    ("Mini Plain Bagel",                   "bagel","round", 45,2.5,"12-pack",   ing("bagel_base"),                   ["LINE-4","LINE-6"],["Loblaws","Metro","Second Harvest"],               "bagel_mini",18000,0.85),
    ("Mini Everything Bagel",              "bagel","round", 45,2.5,"12-pack",   ing("bagel_base","everything"),      ["LINE-4"],        ["Loblaws","Sobeys"],                                "bagel_mini",16800,1.00),
    ("Mini Cinnamon Raisin Bagel",         "bagel","round", 45,2.5,"12-pack",   ing("bagel_cin"),                    ["LINE-6"],        ["Loblaws","Metro"],                                 "bagel_mini",14400,1.00),
    ("Bagel Thin Plain",                   "bagel","round", 55,2.5,"6-pack",    ing("bagel_base"),                   ["LINE-2","LINE-4"],["Loblaws","Metro","Sobeys"],                        "bagel",    10200,1.60),
    ("Bagel Thin Everything",              "bagel","round", 55,2.5,"6-pack",    ing("bagel_base","everything"),      ["LINE-2"],        ["Loblaws","Sobeys"],                                "bagel",    9000, 1.65),
    ("Bagel Thin Sesame",                  "bagel","round", 55,2.5,"6-pack",    ing("bagel_base","sesame"),          ["LINE-4"],        ["Metro","Sobeys"],                                  "bagel",    8400, 1.65),
    ("Pretzel Bagel",                      "bagel","round",110,4.5,"4-pack",    ing("bun_pretzel"),                  ["LINE-2"],        ["Metro","Loblaws"],                                 "bun_pretzel",7200,2.10),
    ("Sourdough Bagel",                    "bagel","round",108,4.5,"4-pack",    ing("bagel_sd"),                     ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    6600, 2.10),
    ("Rye Bagel",                          "bagel","round",105,4.0,"6-pack",    ing("bagel_ww"),                     ["LINE-4"],        ["Metro","Bulk Barn"],                               "bagel",    6600, 1.80),
    ("Salt Bagel",                         "bagel","round",105,4.0,"6-pack",    ing("bagel_base","everything"),      ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    6600, 1.75),
    ("Garlic Bagel",                       "bagel","round",105,4.0,"6-pack",    ing("bagel_base","garlic"),          ["LINE-4"],        ["Loblaws","Tim Hortons"],                           "bagel",    7200, 1.80),
    ("Herb & Cheese Bagel",                "bagel","round",108,4.5,"4-pack",    ing("bagel_base","cheese","herb"),   ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    6000, 2.10),
    ("Sun-dried Tomato Bagel",             "bagel","round",108,4.5,"4-pack",    ing("bagel_base","tomato"),          ["LINE-4"],        ["Metro","Loblaws"],                                 "bagel",    6000, 2.05),
    ("Spinach & Feta Bagel",               "bagel","round",108,4.5,"4-pack",    ing("bagel_base","spinach"),         ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    5400, 2.15),
    ("Chocolate Chip Bagel",               "bagel","round",110,4.5,"4-pack",    ing("bagel_base","choc"),            ["LINE-4"],        ["Loblaws","Metro"],                                 "bagel",    5400, 2.10),
    ("Honey Wheat Bagel",                  "bagel","round",108,4.5,"6-pack",    ing("bagel_ww","maple"),             ["LINE-2"],        ["Loblaws","Metro"],                                 "bagel",    7200, 1.85),
    ("Ancient Grain Bagel",                "bagel","round",110,4.5,"4-pack",    ing("bagel_ww","ancient"),           ["LINE-2"],        ["Metro","Sobeys"],                                  "bagel",    6000, 2.15),
    ("Flaxseed Bagel",                     "bagel","round",110,4.5,"6-pack",    ing("bagel_ww","flax"),              ["LINE-4"],        ["Loblaws","Sobeys"],                                "bagel",    6600, 1.95),
    ("XL Plain Bagel",                     "bagel","round",140,5.5,"4-pack",    ing("bagel_base"),                   ["LINE-2"],        ["Loblaws","Metro"],                                 "bagel",    6000, 2.20),
    ("XL Everything Bagel",                "bagel","round",140,5.5,"4-pack",    ing("bagel_base","everything"),      ["LINE-2"],        ["Loblaws","Sobeys"],                                "bagel",    5400, 2.30),
    ("Jalapeño Cheddar Bagel",             "bagel","round",110,4.5,"4-pack",    ing("bagel_base","jalapeño"),        ["LINE-4"],        ["Metro","Sobeys"],                                  "bagel",    5400, 2.15),
    ("Sweet Onion Bagel",                  "bagel","round",108,4.5,"6-pack",    ing("bagel_base","onion","maple"),   ["LINE-2"],        ["Loblaws","Metro"],                                 "bagel",    6600, 1.90),
    ("Marble Rye Bagel",                   "bagel","round",108,4.5,"4-pack",    ing("bagel_ww"),                     ["LINE-4"],        ["Metro","Bulk Barn"],                               "bagel",    5400, 1.95),
    ("Cranberry Orange Bagel",             "bagel","round",110,4.5,"4-pack",    ing("bagel_base","cranberry"),       ["LINE-2"],        ["Metro","Loblaws"],                                 "bagel",    6000, 2.00),
    ("French Toast Bagel",                 "bagel","round",110,4.5,"4-pack",    ing("bagel_cin","maple"),            ["LINE-4"],        ["Loblaws","Tim Hortons"],                           "bagel",    5400, 2.10),
    ("Protein Bagel",                      "bagel","round",112,5.0,"4-pack",    ing("bagel_ww","ancient","flax"),    ["LINE-2"],        ["Loblaws","Sobeys"],                                "bagel",    6000, 2.20),
    ("12-Pack Plain Bagel",                "bagel","round",105,4.0,"12-pack",   ing("bagel_base"),                   ["LINE-2","LINE-4"],["Bulk Barn","Second Harvest"],                     "bagel",    8400, 1.50),
    ("Bulk Plain Bagel",                   "bagel","round",105,4.0,"bulk-tray", ing("bagel_base"),                   ["LINE-2"],        ["Bulk Barn","Second Harvest"],                      "bagel",    9600, 1.20),
    ("Egg Bagel",                          "bagel","round",108,4.5,"6-pack",    ing("bagel_base"),                   ["LINE-4"],        ["Loblaws","Metro"],                                 "bagel",    7200, 1.90),
    ("Pumpernickel Bagel",                 "bagel","round",105,4.0,"4-pack",    ing("bagel_ww"),                     ["LINE-2"],        ["Metro","Bulk Barn"],                               "bagel",    5400, 1.85),
    ("Lemon Poppy Bagel",                  "bagel","round",108,4.5,"4-pack",    ing("bagel_base","poppy"),           ["LINE-4"],        ["Metro","Sobeys"],                                  "bagel",    6000, 1.95),
    ("Cheese Everything Bagel",            "bagel","round",112,5.0,"4-pack",    ing("bagel_base","everything","asiago"),["LINE-2"],     ["Loblaws","Metro"],                                 "bagel",    5400, 2.20),
    ("Sesame Whole Wheat Bagel",           "bagel","round",108,4.5,"6-pack",    ing("bagel_ww","sesame"),            ["LINE-4"],        ["Sobeys","Metro"],                                  "bagel",    7200, 1.85),
    ("Pumpkin Spice Bagel",                "bagel","round",110,4.5,"4-pack",    ing("bagel_base","pumpkin"),         ["LINE-2"],        ["Loblaws","Metro"],                                 "bagel",    4800, 2.05),
    ("Coconut Almond Bagel",               "bagel","round",110,4.5,"4-pack",    ing("bagel_base","almond","peshwari"),["LINE-4"],       ["Metro","Bulk Barn"],                               "bagel",    4800, 2.15),
    ("Smoked Gouda Bagel",                 "bagel","round",112,5.0,"4-pack",    ing("bagel_base","cheese"),          ["LINE-2"],        ["Metro","Loblaws"],                                 "bagel",    4800, 2.25),

    # ── NAAN (091–115) ────────────────────────────────────────────────────────
    ("Garlic Naan Large",                  "naan","oval", 90,5.0,"bulk-tray",   ing("naan_base","butter_garlic"),    ["LINE-3","LINE-5"],["Tim Hortons","Bulk Barn"],                         "naan",     10800,2.10),
    ("Plain Naan",                         "naan","oval", 85,5.0,"bulk-tray",   ing("naan_base"),                    ["LINE-3","LINE-5"],["Tim Hortons","Bulk Barn","Second Harvest"],        "naan",     12000,1.90),
    ("Butter Garlic Naan",                 "naan","oval", 92,5.0,"bulk-tray",   ing("naan_base","butter_garlic"),    ["LINE-3"],        ["Tim Hortons","Metro"],                             "naan",     9600, 2.20),
    ("Whole Wheat Naan",                   "naan","oval", 88,5.0,"bulk-tray",   ing("naan_ww"),                      ["LINE-5"],        ["Metro","Sobeys","Bulk Barn"],                      "naan",     8400, 2.05),
    ("Cheese Naan",                        "naan","oval", 95,5.5,"4-pack",      ing("naan_base","cheese"),           ["LINE-3"],        ["Tim Hortons","Metro"],                             "naan",     7200, 2.40),
    ("Peshwari Naan",                      "naan","oval", 95,5.5,"4-pack",      ing("naan_base","peshwari"),         ["LINE-5"],        ["Metro","Bulk Barn"],                               "naan",     6000, 2.50),
    ("Spinach Naan",                       "naan","oval", 88,5.0,"bulk-tray",   ing("naan_base","spinach"),          ["LINE-3"],        ["Metro","Sobeys"],                                  "naan",     7200, 2.10),
    ("Chili Garlic Naan",                  "naan","oval", 90,5.0,"4-pack",      ing("naan_base","garlic","jalapeño"),["LINE-5"],        ["Metro","Tim Hortons"],                             "naan",     6600, 2.25),
    ("Herb Butter Naan",                   "naan","oval", 92,5.0,"4-pack",      ing("naan_base","herb","butter_garlic"),["LINE-3"],    ["Loblaws","Metro"],                                 "naan",     7200, 2.25),
    ("Mini Plain Naan",                    "naan","oval", 45,3.0,"12-pack",     ing("naan_base"),                    ["LINE-5"],        ["Loblaws","Metro","Second Harvest"],                "naan",     14400,1.20),
    ("Mini Garlic Naan",                   "naan","oval", 45,3.0,"12-pack",     ing("naan_base","butter_garlic"),    ["LINE-3","LINE-5"],["Loblaws","Metro"],                                "naan",     13200,1.30),
    ("XL Garlic Naan",                     "naan","oval",130,6.0,"4-pack",      ing("naan_base","butter_garlic"),    ["LINE-3"],        ["Tim Hortons","Bulk Barn"],                         "naan",     6000, 2.80),
    ("XL Plain Naan",                      "naan","oval",130,6.0,"4-pack",      ing("naan_base"),                    ["LINE-5"],        ["Tim Hortons","Bulk Barn"],                         "naan",     6000, 2.60),
    ("Roasted Onion Naan",                 "naan","oval", 90,5.0,"4-pack",      ing("naan_base","onion"),            ["LINE-3"],        ["Metro","Sobeys"],                                  "naan",     6600, 2.15),
    ("Sun-dried Tomato Naan",              "naan","oval", 90,5.0,"4-pack",      ing("naan_base","tomato"),           ["LINE-5"],        ["Metro","Loblaws"],                                 "naan",     6000, 2.20),
    ("Cheese Garlic Naan",                 "naan","oval", 95,5.5,"4-pack",      ing("naan_base","cheese","garlic"),  ["LINE-3"],        ["Tim Hortons","Loblaws"],                           "naan",     6600, 2.45),
    ("Sesame Naan",                        "naan","oval", 90,5.0,"4-pack",      ing("naan_base","sesame"),           ["LINE-5"],        ["Metro","Sobeys"],                                  "naan",     6600, 2.10),
    ("Coriander Naan",                     "naan","oval", 88,5.0,"bulk-tray",   ing("naan_base","herb"),             ["LINE-3"],        ["Tim Hortons","Bulk Barn"],                         "naan",     7200, 2.05),
    ("Turmeric Naan",                      "naan","oval", 88,5.0,"bulk-tray",   ing("naan_ww"),                      ["LINE-5"],        ["Metro","Bulk Barn"],                               "naan",     6600, 2.10),
    ("Multigrain Naan",                    "naan","oval", 92,5.5,"4-pack",      ing("naan_ww","oat","flax"),         ["LINE-3"],        ["Metro","Sobeys"],                                  "naan",     6600, 2.20),
    ("Ancient Grain Naan",                 "naan","oval", 92,5.5,"4-pack",      ing("naan_ww","ancient"),            ["LINE-5"],        ["Metro","Bulk Barn"],                               "naan",     6000, 2.30),
    ("Stuffed Cheese Naan",                "naan","oval",110,6.0,"4-pack",      ing("naan_base","cheese"),           ["LINE-3"],        ["Tim Hortons","Metro"],                             "naan",     5400, 2.80),
    ("Tandoori Naan",                      "naan","oval", 88,5.0,"bulk-tray",   ing("naan_base"),                    ["LINE-3","LINE-5"],["Tim Hortons","Bulk Barn"],                         "naan",     8400, 2.00),
    ("Bulk Plain Naan",                    "naan","oval", 85,5.0,"bulk-tray",   ing("naan_base"),                    ["LINE-5"],        ["Bulk Barn","Second Harvest"],                      "naan",     10800,1.60),
    ("Maple Butter Naan",                  "naan","oval", 92,5.0,"4-pack",      ing("naan_base","maple","butter_garlic"),["LINE-3"],    ["Loblaws","Metro"],                                 "naan",     6000, 2.35),

    # ── FLATBREADS (116–140) ──────────────────────────────────────────────────
    ("Sourdough Flatbread",                "flatbread","rectangular",80,4.0,"24-pack",  ing("flatbread_sd"),                          ["LINE-5","LINE-1"],["Metro","Bulk Barn"],          "flatbread_sd",7200, 1.65),
    ("Herb Flatbread",                     "flatbread","rectangular",75,4.0,"24-pack",  ing("flatbread_base","herb"),                 ["LINE-1"],        ["Metro","Loblaws"],             "flatbread",   6600, 1.55),
    ("Multigrain Flatbread",               "flatbread","rectangular",80,4.0,"24-pack",  ing("flatbread_base","oat","flax"),           ["LINE-5"],        ["Sobeys","Metro"],              "flatbread",   6600, 1.70),
    ("Ancient Grain Flatbread",            "flatbread","rectangular",82,4.5,"24-pack",  ing("flatbread_sd","ancient"),                ["LINE-1"],        ["Metro","Sobeys"],              "flatbread_sd",6000, 1.80),
    ("Rosemary Olive Flatbread",           "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_base","herb","tomato"),        ["LINE-5"],        ["Metro","Loblaws"],             "flatbread",   6600, 1.70),
    ("Garlic Flatbread",                   "flatbread","rectangular",76,4.0,"24-pack",  ing("flatbread_base","garlic"),               ["LINE-1"],        ["Tim Hortons","Metro"],         "flatbread",   7200, 1.55),
    ("Sesame Flatbread",                   "flatbread","rectangular",76,4.0,"24-pack",  ing("flatbread_base","sesame"),               ["LINE-5"],        ["Metro","Sobeys"],              "flatbread",   6600, 1.55),
    ("Whole Wheat Flatbread",              "flatbread","rectangular",80,4.0,"24-pack",  ing("flatbread_base"),                        ["LINE-1","LINE-5"],["Loblaws","Metro","Sobeys"],   "flatbread",   8400, 1.60),
    ("Rye Flatbread",                      "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_base"),                        ["LINE-1"],        ["Metro","Bulk Barn"],           "flatbread",   5400, 1.60),
    ("Spelt Flatbread",                    "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_sd","ancient"),                ["LINE-5"],        ["Metro","Bulk Barn"],           "flatbread_sd",5400, 1.75),
    ("Flaxseed Flatbread",                 "flatbread","rectangular",80,4.0,"24-pack",  ing("flatbread_base","flax"),                 ["LINE-1"],        ["Sobeys","Metro"],              "flatbread",   6000, 1.70),
    ("Sun-dried Tomato Flatbread",         "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_base","tomato"),               ["LINE-5"],        ["Metro","Loblaws"],             "flatbread",   5400, 1.70),
    ("Spinach Flatbread",                  "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_base","spinach"),              ["LINE-1"],        ["Loblaws","Metro"],             "flatbread",   5400, 1.65),
    ("Za'atar Flatbread",                  "flatbread","rectangular",78,4.0,"24-pack",  ing("flatbread_base","zaatar"),               ["LINE-5"],        ["Metro","Bulk Barn"],           "flatbread",   5400, 1.80),
    ("Onion Flatbread",                    "flatbread","rectangular",76,4.0,"24-pack",  ing("flatbread_base","onion"),                ["LINE-1"],        ["Tim Hortons","Metro"],         "flatbread",   6000, 1.55),
    ("Focaccia Plain",                     "flatbread","rectangular",100,5.0,"single",  ing("flatbread_base","herb"),                 ["LINE-5"],        ["Metro","Sobeys"],              "flatbread",   4800, 2.50),
    ("Focaccia Rosemary",                  "flatbread","rectangular",100,5.0,"single",  ing("flatbread_sd","herb"),                   ["LINE-1"],        ["Metro","Loblaws"],             "flatbread_sd",4800, 2.60),
    ("Focaccia Olive & Tomato",            "flatbread","rectangular",100,5.0,"single",  ing("flatbread_base","herb","tomato"),        ["LINE-5"],        ["Metro","Sobeys"],              "flatbread",   4200, 2.65),
    ("Lavash Plain",                       "flatbread","rectangular", 60,3.0,"bulk-tray",ing("flatbread_base"),                       ["LINE-1"],        ["Tim Hortons","Bulk Barn"],     "flatbread",   8400, 1.10),
    ("Lavash Sesame",                      "flatbread","rectangular", 60,3.0,"bulk-tray",ing("flatbread_base","sesame"),              ["LINE-5"],        ["Tim Hortons","Bulk Barn"],     "flatbread",   7200, 1.15),
    ("Crisp Flatbread Original",           "flatbread","rectangular", 30,1.5,"24-pack",  ing("flatbread_base"),                       ["LINE-1"],        ["Loblaws","Metro"],             "flatbread",   9600, 1.20),
    ("Crisp Flatbread Herb",               "flatbread","rectangular", 30,1.5,"24-pack",  ing("flatbread_base","herb"),                ["LINE-5"],        ["Metro","Sobeys"],              "flatbread",   7800, 1.25),
    ("Pita Plain",                         "flatbread","round",      65,3.5,"8-pack",    ing("pita_base"),                            ["LINE-1","LINE-5"],["Loblaws","Metro","Tim Hortons"],"pita",     12000,1.10),
    ("Pita Whole Wheat",                   "flatbread","round",      68,3.5,"8-pack",    ing("pita_base"),                            ["LINE-1"],        ["Loblaws","Sobeys"],            "pita",       9600, 1.20),
    ("Pita Mini",                          "flatbread","round",      30,2.0,"12-pack",   ing("pita_base"),                            ["LINE-5"],        ["Loblaws","Metro","Second Harvest"],"pita",   14400,0.80),

    # ── BUNS & ROLLS (141–180) ────────────────────────────────────────────────
    ("Brioche Slider Bun",                 "bun","round", 40,2.0,"12-pack",     ing("bun_brioche"),                   ["LINE-6","LINE-7"],["Tim Hortons","Second Harvest"],                "bun_brioche",12000,2.40),
    ("Brioche Burger Bun",                 "bun","round", 75,3.5,"6-pack",      ing("bun_brioche"),                   ["LINE-6"],        ["Tim Hortons","Loblaws"],                        "bun_brioche",9600, 2.80),
    ("Brioche Hot Dog Bun",                "bun","oval",  65,3.0,"8-pack",      ing("bun_brioche"),                   ["LINE-7"],        ["Tim Hortons","Metro"],                          "bun_brioche",9000, 2.60),
    ("Potato Burger Bun",                  "bun","round", 80,4.0,"6-pack",      ing("bun_potato"),                    ["LINE-6"],        ["Loblaws","Metro","Sobeys"],                     "bun",        9600, 2.10),
    ("Potato Slider Bun",                  "bun","round", 42,2.0,"12-pack",     ing("bun_potato"),                    ["LINE-6","LINE-7"],["Loblaws","Tim Hortons"],                       "bun",        12000,1.60),
    ("Potato Hot Dog Bun",                 "bun","oval",  68,3.5,"8-pack",      ing("bun_potato"),                    ["LINE-7"],        ["Loblaws","Metro"],                              "bun",        9600, 1.95),
    ("Sesame Burger Bun",                  "bun","round", 78,3.5,"6-pack",      ing("bun_base","sesame"),             ["LINE-6","LINE-7"],["Loblaws","Metro","Sobeys","Tim Hortons"],      "bun",        10800,1.80),
    ("Sesame Slider Bun",                  "bun","round", 40,2.0,"12-pack",     ing("bun_base","sesame"),             ["LINE-7"],        ["Loblaws","Tim Hortons"],                        "bun",        13200,1.40),
    ("Kaiser Roll",                        "bun","round", 75,3.5,"6-pack",      ing("bun_base","sesame","poppy"),     ["LINE-6"],        ["Metro","Sobeys","Loblaws"],                     "bun",        8400, 1.90),
    ("Ciabatta Roll",                      "bun","oval",  80,4.0,"6-pack",      ing("flatbread_sd"),                  ["LINE-6"],        ["Metro","Loblaws"],                              "bun",        6600, 2.20),
    ("Pretzel Burger Bun",                 "bun","round", 85,4.0,"4-pack",      ing("bun_pretzel"),                   ["LINE-7"],        ["Metro","Loblaws"],                              "bun_pretzel",6600, 2.40),
    ("Pretzel Slider Bun",                 "bun","round", 42,2.0,"12-pack",     ing("bun_pretzel"),                   ["LINE-6"],        ["Metro","Tim Hortons"],                          "bun_pretzel",9600, 1.80),
    ("Pretzel Hot Dog Bun",                "bun","oval",  68,3.5,"6-pack",      ing("bun_pretzel"),                   ["LINE-7"],        ["Metro","Loblaws"],                              "bun_pretzel",7200, 2.20),
    ("Soft Dinner Roll",                   "bun","round", 45,2.5,"12-pack",     ing("bun_base"),                      ["LINE-6","LINE-7"],["Loblaws","Metro","Sobeys","Second Harvest"],   "bun",        15600,0.85),
    ("Crusty Dinner Roll",                 "bun","round", 50,2.5,"12-pack",     ing("flatbread_sd"),                  ["LINE-6"],        ["Metro","Loblaws"],                              "bun",        12000,1.00),
    ("Sweet Hawaiian Bun",                 "bun","round", 55,2.5,"12-pack",     ing("bun_brioche","maple"),           ["LINE-7"],        ["Loblaws","Metro"],                              "bun_brioche",10800,1.60),
    ("Cheese Bun",                         "bun","round", 75,3.5,"6-pack",      ing("bun_base","cheese"),             ["LINE-6"],        ["Metro","Tim Hortons"],                          "bun",        7200, 2.00),
    ("Herb Focaccia Bun",                  "bun","round", 80,4.0,"4-pack",      ing("flatbread_base","herb"),         ["LINE-7"],        ["Metro","Loblaws"],                              "bun",        6000, 2.30),
    ("Sourdough Bun",                      "bun","round", 80,4.0,"4-pack",      ing("flatbread_sd"),                  ["LINE-6"],        ["Metro","Sobeys"],                               "bun",        6600, 2.20),
    ("Multigrain Burger Bun",              "bun","round", 80,4.0,"6-pack",      ing("bun_base","oat","flax"),         ["LINE-6","LINE-7"],["Loblaws","Metro","Sobeys"],                    "bun",        8400, 2.00),
    ("Whole Wheat Burger Bun",             "bun","round", 78,4.0,"6-pack",      ing("bun_base"),                      ["LINE-7"],        ["Loblaws","Metro","Sobeys"],                     "bun",        9000, 1.90),
    ("Ancient Grain Burger Bun",           "bun","round", 80,4.5,"4-pack",      ing("bun_base","ancient"),            ["LINE-6"],        ["Metro","Sobeys"],                               "bun",        6000, 2.20),
    ("Onion Burger Bun",                   "bun","round", 78,3.5,"6-pack",      ing("bun_base","onion"),              ["LINE-7"],        ["Metro","Tim Hortons"],                          "bun",        7800, 1.85),
    ("Garlic Herb Bun",                    "bun","round", 78,3.5,"6-pack",      ing("bun_base","garlic","herb"),      ["LINE-6"],        ["Metro","Loblaws"],                              "bun",        7200, 1.95),
    ("Jalapeño Cheddar Bun",               "bun","round", 80,4.0,"4-pack",      ing("bun_base","jalapeño"),           ["LINE-7"],        ["Metro","Sobeys"],                               "bun",        5400, 2.20),
    ("Poppyseed Bun",                      "bun","round", 75,3.5,"6-pack",      ing("bun_base","poppy"),              ["LINE-6"],        ["Loblaws","Metro"],                              "bun",        7800, 1.80),
    ("Everything Bun",                     "bun","round", 78,3.5,"4-pack",      ing("bun_base","everything"),         ["LINE-7"],        ["Loblaws","Metro"],                              "bun",        6600, 2.00),
    ("Long Sub Roll",                      "bun","oval", 110,5.0,"6-pack",      ing("bun_base"),                      ["LINE-6","LINE-7"],["Tim Hortons","Loblaws","Metro"],               "bun",        8400, 1.80),
    ("Short Sub Roll",                     "bun","oval",  75,3.5,"8-pack",      ing("bun_base"),                      ["LINE-7"],        ["Tim Hortons","Metro"],                          "bun",        9000, 1.50),
    ("Italian Roll",                       "bun","oval",  80,4.0,"6-pack",      ing("flatbread_sd"),                  ["LINE-6"],        ["Metro","Loblaws"],                              "bun",        7200, 1.90),
    ("French Roll",                        "bun","oval",  75,3.5,"6-pack",      ing("flatbread_base"),                ["LINE-7"],        ["Metro","Loblaws"],                              "bun",        7800, 1.80),
    ("Rye Burger Bun",                     "bun","round", 78,4.0,"4-pack",      ing("bun_base"),                      ["LINE-6"],        ["Metro","Bulk Barn"],                            "bun",        5400, 1.90),
    ("Egg Bun",                            "bun","round", 75,3.5,"6-pack",      ing("bun_brioche"),                   ["LINE-7"],        ["Metro","Loblaws"],                              "bun_brioche",7200, 2.10),
    ("Butter Bun",                         "bun","round", 70,3.0,"12-pack",     ing("bun_brioche"),                   ["LINE-6"],        ["Loblaws","Metro"],                              "bun_brioche",9600, 1.60),
    ("Pull-Apart Dinner Roll",             "bun","round", 42,2.0,"12-pack",     ing("bun_base"),                      ["LINE-7"],        ["Loblaws","Metro","Second Harvest"],             "bun",        13200,0.90),
    ("Seed Medley Bun",                    "bun","round", 78,4.0,"4-pack",      ing("bun_base","sesame","poppy","flax"),["LINE-6"],      ["Metro","Sobeys"],                               "bun",        5400, 2.10),
    ("Rustic Sourdough Roll",              "bun","round", 85,4.5,"4-pack",      ing("flatbread_sd"),                  ["LINE-7"],        ["Metro","Loblaws"],                              "bun",        4800, 2.30),
    ("Sweet Milk Bun",                     "bun","round", 55,2.5,"10-pack",     ing("bun_brioche"),                   ["LINE-6"],        ["Loblaws","Metro"],                              "bun_brioche",10800,1.40),
    ("Pumpernickel Bun",                   "bun","round", 78,4.0,"4-pack",      ing("bun_base"),                      ["LINE-7"],        ["Metro","Bulk Barn"],                            "bun",        5400, 1.90),
    ("Bulk Slider Bun",                    "bun","round", 38,2.0,"bulk-tray",   ing("bun_base"),                      ["LINE-6","LINE-7"],["Bulk Barn","Second Harvest","Tim Hortons"],    "bun",        14400,0.80),

    # ── SPECIALTY (181–200) ───────────────────────────────────────────────────
    ("Plain Croissant",                    "croissant","irregular",55,3.0,"4-pack",    ing("croissant_base"),                        ["LINE-7"],        ["Metro","Loblaws"],             "croissant",  6000, 2.80),
    ("Butter Croissant",                   "croissant","irregular",58,3.0,"4-pack",    ing("croissant_base"),                        ["LINE-6"],        ["Tim Hortons","Metro"],         "croissant",  7200, 2.90),
    ("Almond Croissant",                   "croissant","irregular",65,3.5,"2-pack",    ing("croissant_base","almond"),               ["LINE-7"],        ["Metro","Loblaws"],             "croissant",  4200, 3.50),
    ("Chocolate Croissant",                "croissant","irregular",60,3.0,"2-pack",    ing("croissant_base","choc"),                 ["LINE-6"],        ["Tim Hortons","Loblaws"],       "croissant",  5400, 3.20),
    ("Flour Wrap (10\")",                  "wrap","round",      45,2.0,"8-pack",       ing("wrap_base"),                             ["LINE-6","LINE-7"],["Loblaws","Metro","Sobeys","Tim Hortons"],"wrap",14400,1.00),
    ("Whole Wheat Wrap (10\")",            "wrap","round",      47,2.0,"8-pack",       ing("wrap_base"),                             ["LINE-7"],        ["Loblaws","Metro","Sobeys"],    "wrap",       12000,1.05),
    ("Spinach Wrap (10\")",                "wrap","round",      47,2.0,"8-pack",       ing("wrap_base","spinach"),                   ["LINE-6"],        ["Loblaws","Metro"],             "wrap",       9600, 1.10),
    ("Tomato Wrap (10\")",                 "wrap","round",      47,2.0,"8-pack",       ing("wrap_base","tomato"),                    ["LINE-7"],        ["Loblaws","Metro"],             "wrap",       8400, 1.10),
    ("Ancient Grain Wrap (10\")",          "wrap","round",      48,2.0,"6-pack",       ing("wrap_base","ancient"),                   ["LINE-6"],        ["Metro","Sobeys"],              "wrap",       7200, 1.20),
    ("Flour Tortilla 6\"",                 "wrap","round",      28,1.5,"12-pack",      ing("wrap_base"),                             ["LINE-7"],        ["Loblaws","Tim Hortons","Metro"],"wrap",      16800,0.60),
    ("Flour Tortilla 8\"",                 "wrap","round",      38,2.0,"10-pack",      ing("wrap_base"),                             ["LINE-6","LINE-7"],["Loblaws","Metro","Sobeys","Tim Hortons"],"wrap",15600,0.75),
    ("Flour Tortilla 12\"",                "wrap","round",      55,2.5,"8-pack",       ing("wrap_base"),                             ["LINE-6"],        ["Loblaws","Tim Hortons","Bulk Barn"],"wrap", 12000,0.95),
    ("Whole Wheat Tortilla 8\"",           "wrap","round",      40,2.0,"10-pack",      ing("wrap_base"),                             ["LINE-7"],        ["Loblaws","Metro","Sobeys"],    "wrap",       12000,0.80),
    ("Spinach Tortilla 8\"",               "wrap","round",      40,2.0,"10-pack",      ing("wrap_base","spinach"),                   ["LINE-6"],        ["Loblaws","Metro"],             "wrap",       9600, 0.85),
    ("Pita Pocket Plain",                  "flatbread","round",  68,3.5,"6-pack",      ing("pita_base"),                             ["LINE-6"],        ["Loblaws","Metro","Tim Hortons"],"pita",     10800,1.20),
    ("Pita Pocket Whole Wheat",            "flatbread","round",  70,3.5,"6-pack",      ing("pita_base"),                             ["LINE-7"],        ["Loblaws","Sobeys"],            "pita",       9000, 1.30),
    ("Mini Pita Pocket",                   "flatbread","round",  32,2.0,"12-pack",     ing("pita_base"),                             ["LINE-6"],        ["Loblaws","Metro","Second Harvest"],"pita",  13200,0.85),
    ("Cheese Twist",                       "bun","irregular",   35,2.0,"6-pack",       ing("croissant_base","cheese"),               ["LINE-7"],        ["Tim Hortons","Metro"],         "croissant",  5400, 2.20),
    ("Garlic Twist",                       "bun","irregular",   35,2.0,"6-pack",       ing("bun_base","garlic","herb"),              ["LINE-6"],        ["Tim Hortons","Loblaws"],       "bun",        6000, 2.00),
    ("Chocolate Chip Brioche Roll",        "bun","round",       60,3.0,"4-pack",       ing("bun_brioche","choc"),                    ["LINE-7"],        ["Loblaws","Metro"],             "bun_brioche",5400, 2.80),
]

products = []
for i, r in enumerate(RAW, start=1):
    sku   = f"SKU-{i:03d}"
    lines = r[7]
    products.append((
        sku, r[0], r[1], r[2],   # sku_id, name, category, shape
        float(r[3]), float(r[4]), r[5],  # weight, tolerance, pack
        r[6],                     # ingredients (already json)
        json.dumps(lines),        # line
        json.dumps(r[8]),         # customers
        json.dumps(users_for(lines)),  # users_involved
        DESC[r[9]],               # production_desc
        r[10],                    # daily_production_qty
        float(r[11]),             # price_per_unit_cad
    ))

cur.executemany(
    "INSERT INTO products VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
    products,
)

# ── SEED: CUSTOMERS (6 accounts) ─────────────────────────────────────────────
# Build per-customer SKU lists from the products we just seeded
_cust_skus: dict[str, list[str]] = {
    "Loblaws": [], "Tim Hortons": [], "Metro": [],
    "Sobeys": [], "Bulk Barn": [], "Second Harvest": [],
}
for i, r in enumerate(RAW, start=1):
    for cname in r[8]:          # r[8] = customers list
        if cname in _cust_skus:
            _cust_skus[cname].append(f"SKU-{i:03d}")

customers = [
    # (customer_id, name, type, products, location, importance)
    ("CUST-001", "Loblaws",        "retail",       json.dumps(_cust_skus["Loblaws"]),        "Brampton, ON",   "high"),
    ("CUST-002", "Tim Hortons",    "foodservice",  json.dumps(_cust_skus["Tim Hortons"]),    "Toronto, ON",    "high"),
    ("CUST-003", "Metro",          "retail",       json.dumps(_cust_skus["Metro"]),          "Toronto, ON",    "high"),
    ("CUST-004", "Sobeys",         "retail",       json.dumps(_cust_skus["Sobeys"]),         "Mississauga, ON","mid"),
    ("CUST-005", "Bulk Barn",      "wholesale",    json.dumps(_cust_skus["Bulk Barn"]),      "Burlington, ON", "mid"),
    ("CUST-006", "Second Harvest", "wholesale",    json.dumps(_cust_skus["Second Harvest"]), "Toronto, ON",    "low"),
]
cur.executemany(
    "INSERT OR IGNORE INTO customers VALUES (?,?,?,?,?,?)",
    customers,
)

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
    # Metro — Sourdough Flatbread (LINE-5, deck oven burn scenario)
    ("CUST-003", "SKU-116", 0.05, 1, 0),
    # Loblaws — Garlic Herb Bun (LINE-6, convection fan scenario)
    ("CUST-001", "SKU-164", 0.04, 1, 1),
    # Tim Hortons — Plain Croissant (LINE-7, lamination failure scenario)
    ("CUST-002", "SKU-181", 0.06, 0, 1),
]
cur.executemany(
    "INSERT OR IGNORE INTO customer_specs(customer_id,sku_id,max_defect_pct,repack_approved,b_grade_approved) VALUES (?,?,?,?,?)",
    specs,
)

# ── SEED: BATCHES + QC RESULTS + DECISIONS ────────────────────────────────────

# Clear append-only tables so re-runs stay idempotent
# tables are fully dropped and recreated above — no manual deletes needed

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
    'BATCH-002','extend_run',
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

# --- Scenario 5: DECK OVEN BURN on LINE-5 (Metro Sourdough Flatbread) ---
# 7.78% burn_mark rate — breaches Metro 5% SLA. 5 food_safety events (high-temp acrylamide risk).
# Deck oven Zone 2 thermocouple fault. Running at 90% capacity.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-005','SKU-116','CUST-003','LINE-5',
    1800,1350,105,'at_risk',?,?)""",
    (fmt(base_time + timedelta(hours=1)), fmt(base_time + timedelta(hours=5))))

_b5_start = base_time + timedelta(hours=1, minutes=5)
for i in range(50):    # burn_mark cosmetic
    t = _b5_start + timedelta(minutes=i * 1.6 + random.uniform(-0.5, 0.5))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"burn_mark","cosmetic",round(random.uniform(0.72,0.92),2)))
for i in range(15):    # burn_mark functional
    t = _b5_start + timedelta(minutes=10 + i * 4 + random.uniform(-0.5, 0.5))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"burn_mark","functional",round(random.uniform(0.80,0.95),2)))
for i in range(5):     # burn_mark food_safety — high-temp acrylamide risk
    t = _b5_start + timedelta(minutes=60 + i * 8 + random.uniform(-0.3, 0.3))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"burn_mark","food_safety",round(random.uniform(0.88,0.97),2)))
for i in range(20):    # shape_variance cosmetic (uneven heat warping flatbread)
    t = _b5_start + timedelta(minutes=i * 3 + 5 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"shape_variance","cosmetic",round(random.uniform(0.65,0.87),2)))
for i in range(5):     # shape_variance functional
    t = _b5_start + timedelta(minutes=20 + i * 10 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"shape_variance","functional",round(random.uniform(0.75,0.90),2)))
for i in range(10):    # size_out_of_spec cosmetic (thermal expansion causing size variance)
    t = _b5_start + timedelta(minutes=i * 6 + 2 + random.uniform(-0.5, 0.5))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-005","SKU-116",fmt(t),"size_out_of_spec","cosmetic",round(random.uniform(0.70,0.85),2)))

# --- Scenario 6: CONVECTION FAN ISSUE on LINE-6 (Loblaws Garlic Herb Bun) ---
# 6.2% defect rate — breaches Loblaws strict 4% SLA. Fan motor speed drop causes
# uneven heat: some zones over-bake (burn_mark), others under-bake (underbaked).
# Missing topping (missing_topping) where fan disrupts seed adhesion.
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-006','SKU-164','CUST-001','LINE-6',
    2400,1872,116,'at_risk',?,?)""",
    (fmt(base_time + timedelta(minutes=30)), fmt(base_time + timedelta(hours=4, minutes=30))))

_b6_start = base_time + timedelta(minutes=35)
for i in range(30):    # burn_mark cosmetic (hot zones from uneven fan)
    t = _b6_start + timedelta(minutes=i * 2 + random.uniform(-0.8, 0.8))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"burn_mark","cosmetic",round(random.uniform(0.71,0.89),2)))
for i in range(25):    # burn_mark functional
    t = _b6_start + timedelta(minutes=15 + i * 5 + random.uniform(-0.5, 0.5))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"burn_mark","functional",round(random.uniform(0.79,0.94),2)))
for i in range(5):     # burn_mark food_safety (severe hot zones)
    t = _b6_start + timedelta(minutes=90 + i * 6 + random.uniform(-0.3, 0.3))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"burn_mark","food_safety",round(random.uniform(0.85,0.96),2)))
for i in range(18):    # underbaked cosmetic (cold zones from low fan speed)
    t = _b6_start + timedelta(minutes=i * 4 + 8 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"underbaked","cosmetic",round(random.uniform(0.68,0.86),2)))
for i in range(17):    # underbaked functional
    t = _b6_start + timedelta(minutes=30 + i * 5 + random.uniform(-0.8, 0.8))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"underbaked","functional",round(random.uniform(0.77,0.93),2)))
for i in range(21):    # missing_topping cosmetic (fan disrupts seed curtain)
    t = _b6_start + timedelta(minutes=i * 7 + 3 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-006","SKU-164",fmt(t),"missing_topping","cosmetic",round(random.uniform(0.66,0.84),2)))

# --- Scenario 7: LAMINATION FAILURE on LINE-7 (Tim Hortons Plain Croissant) ---
# 8.1% defect rate — breaches Tim Hortons 6% SLA. Butter block too warm during lamination
# causes butter smearing, collapsing 27-layer structure. Shape variance is primary defect
# (layers merge → irregular shape). Crack secondary (weakened lamination separates during bake).
cur.execute("""INSERT OR IGNORE INTO batches VALUES (
    'BATCH-007','SKU-181','CUST-002','LINE-7',
    1500,1050,85,'at_risk',?,?)""",
    (fmt(base_time - timedelta(hours=2)), fmt(base_time + timedelta(hours=2))))

_b7_start = base_time - timedelta(hours=2) + timedelta(minutes=5)
for i in range(15):    # shape_variance cosmetic (minor layer merge, visible but not structural)
    t = _b7_start + timedelta(minutes=i * 3 + random.uniform(-0.8, 0.8))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"shape_variance","cosmetic",round(random.uniform(0.73,0.88),2)))
for i in range(35):    # shape_variance functional (severe layer collapse — dominant defect)
    t = _b7_start + timedelta(minutes=5 + i * 3.5 + random.uniform(-0.5, 0.5))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"shape_variance","functional",round(random.uniform(0.82,0.96),2)))
for i in range(10):    # crack cosmetic (surface splits from weak layers)
    t = _b7_start + timedelta(minutes=i * 4 + 10 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"crack","cosmetic",round(random.uniform(0.70,0.85),2)))
for i in range(15):    # crack functional (deep structural cracks during bake expansion)
    t = _b7_start + timedelta(minutes=20 + i * 5 + random.uniform(-0.8, 0.8))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"crack","functional",round(random.uniform(0.80,0.95),2)))
for i in range(4):     # size_out_of_spec cosmetic (compressed by butter smear)
    t = _b7_start + timedelta(minutes=i * 8 + 15 + random.uniform(-1, 1))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"size_out_of_spec","cosmetic",round(random.uniform(0.68,0.83),2)))
for i in range(6):     # size_out_of_spec functional
    t = _b7_start + timedelta(minutes=30 + i * 6 + random.uniform(-0.8, 0.8))
    cur.execute("INSERT INTO qc_results(batch_id,sku_id,timestamp,defect_type,severity,confidence_score) VALUES (?,?,?,?,?,?)",
        ("BATCH-007","SKU-181",fmt(t),"size_out_of_spec","functional",round(random.uniform(0.76,0.91),2)))

# ── SEED: USERS ──────────────────────────────────────────────────────────────
# (name, role, username, password, availability, line_id, location, email)
# Matches the people hardcoded in front/line-detail.html (Involved People + Notify tabs).

users = [
    # LINE-2 core team (matches front/line-detail.html hardcoded people)
    ("Sarah Mitchell",   "Line Supervisor",      "sarah.mitchell",   "pass123", "online",  "LINE-2", "Zone 3 — Oven",         "s.mitchell@maridian.com"),
    ("James Okafor",     "Quality Inspector",    "james.okafor",     "pass123", "online",  "LINE-2", "QA Station 2",          "j.okafor@maridian.com"),
    ("Priya Nair",       "Maintenance Tech",     "priya.nair",       "pass123", "busy",    "LINE-2", "LINE-2 Mechanical",     "p.nair@maridian.com"),
    ("Carlos Mendes",    "Production Coord.",    "carlos.mendes",    "pass123", "online",  "LINE-2", "Control Room",          "c.mendes@maridian.com"),
    ("Dana Kowalski",    "Food Safety Officer",  "dana.kowalski",    "pass123", "offline", None,     "Food Safety Lab",       "d.kowalski@maridian.com"),
    ("Raj Patel",        "Plant Manager",        "raj.patel",        "pass123", "busy",    None,     "Management Office",     "r.patel@maridian.com"),
    ("Mei Lin",          "Account Manager",      "mei.lin",          "pass123", "online",  None,     "Sales Office",          "m.lin@maridian.com"),
    ("Aisha Diallo",     "QA Lead",              "aisha.diallo",     "pass123", "online",  "LINE-2", "QA Lab",                "a.diallo@maridian.com"),
    ("Tom Breslin",      "Shift Engineer",       "tom.breslin",      "pass123", "online",  "LINE-1", "Engineering Bay",       "t.breslin@maridian.com"),
    ("Victor Huang",     "Process Tech",         "victor.huang",     "pass123", "offline", "LINE-3", "Process Control Room",  "v.huang@maridian.com"),
    # LINE-1 team
    ("Nina Torres",      "Line Supervisor",      "nina.torres",      "pass123", "online",  "LINE-1", "Zone 1 — Mixing",       "n.torres@maridian.com"),
    ("Ben Adeyemi",      "Quality Inspector",    "ben.adeyemi",      "pass123", "online",  "LINE-1", "QA Station 1",          "b.adeyemi@maridian.com"),
    ("Grace Park",       "Maintenance Tech",     "grace.park",       "pass123", "offline", "LINE-1", "LINE-1 Mechanical",     "g.park@maridian.com"),
    ("Omar Sharif",      "Production Coord.",    "omar.sharif",      "pass123", "busy",    "LINE-1", "Control Room",          "o.sharif@maridian.com"),
    ("Lily Chen",        "QA Inspector",         "lily.chen",        "pass123", "online",  "LINE-1", "QA Station 1B",         "l.chen@maridian.com"),
    # LINE-3 team
    ("Marcus Webb",      "Line Supervisor",      "marcus.webb",      "pass123", "busy",    "LINE-3", "Zone 2 — Proofing",     "m.webb@maridian.com"),
    ("Fatima Hassan",    "Quality Inspector",    "fatima.hassan",    "pass123", "online",  "LINE-3", "QA Station 3",          "f.hassan@maridian.com"),
    ("Ivan Petrov",      "Maintenance Tech",     "ivan.petrov",      "pass123", "online",  "LINE-3", "LINE-3 Mechanical",     "i.petrov@maridian.com"),
    ("Sandra Kim",       "Process Tech",         "sandra.kim",       "pass123", "offline", "LINE-3", "Process Control Room",  "s.kim@maridian.com"),
    ("Leo Fontaine",     "Shift Engineer",       "leo.fontaine",     "pass123", "online",  "LINE-3", "Engineering Bay",       "l.fontaine@maridian.com"),
    # LINE-4 team
    ("Rachel Stone",     "Line Supervisor",      "rachel.stone",     "pass123", "online",  "LINE-4", "Zone 4 — Baking",       "r.stone@maridian.com"),
    ("David Osei",       "Quality Inspector",    "david.osei",       "pass123", "busy",    "LINE-4", "QA Station 4",          "d.osei@maridian.com"),
    ("Anna Korev",       "Maintenance Tech",     "anna.korev",       "pass123", "online",  "LINE-4", "LINE-4 Mechanical",     "a.korev@maridian.com"),
    ("Patrick Dunn",     "Production Coord.",    "patrick.dunn",     "pass123", "offline", "LINE-4", "Control Room",          "p.dunn@maridian.com"),
    ("Zara Ahmed",       "QA Inspector",         "zara.ahmed",       "pass123", "online",  "LINE-4", "QA Station 4B",         "z.ahmed@maridian.com"),
    # LINE-5 team
    ("Chris Nakamura",   "Line Supervisor",      "chris.nakamura",   "pass123", "online",  "LINE-5", "Zone 5 — Cooling",      "c.nakamura@maridian.com"),
    ("Diana Flores",     "Quality Inspector",    "diana.flores",     "pass123", "online",  "LINE-5", "QA Station 5",          "d.flores@maridian.com"),
    ("Erik Svensson",    "Maintenance Tech",     "erik.svensson",    "pass123", "busy",    "LINE-5", "LINE-5 Mechanical",     "e.svensson@maridian.com"),
    ("Tina Boateng",     "Process Tech",         "tina.boateng",     "pass123", "online",  "LINE-5", "Process Control Room",  "t.boateng@maridian.com"),
    ("Hugo Bernard",     "Shift Engineer",       "hugo.bernard",     "pass123", "offline", "LINE-5", "Engineering Bay",       "h.bernard@maridian.com"),
    # LINE-6 team
    ("Layla Mansour",    "Line Supervisor",      "layla.mansour",    "pass123", "online",  "LINE-6", "Zone 6 — Packaging",    "l.mansour@maridian.com"),
    ("Samuel Tremblay",  "Quality Inspector",    "samuel.tremblay",  "pass123", "offline", "LINE-6", "QA Station 6",          "s.tremblay@maridian.com"),
    ("Nadia Volkov",     "Maintenance Tech",     "nadia.volkov",     "pass123", "online",  "LINE-6", "LINE-6 Mechanical",     "n.volkov@maridian.com"),
    ("Kevin O'Brien",    "Production Coord.",    "kevin.obrien",     "pass123", "busy",    "LINE-6", "Control Room",          "k.obrien@maridian.com"),
    ("Yuki Tanaka",      "QA Inspector",         "yuki.tanaka",      "pass123", "online",  "LINE-6", "QA Station 6B",         "y.tanaka@maridian.com"),
    # LINE-7 team
    ("Andre Dubois",     "Line Supervisor",      "andre.dubois",     "pass123", "busy",    "LINE-7", "Zone 7 — Slicing",      "a.dubois@maridian.com"),
    ("Mia Johansson",    "Quality Inspector",    "mia.johansson",    "pass123", "online",  "LINE-7", "QA Station 7",          "m.johansson@maridian.com"),
    ("Ben Carter",       "Maintenance Tech",     "ben.carter",       "pass123", "online",  "LINE-7", "LINE-7 Mechanical",     "b.carter@maridian.com"),
    ("Amara Diop",       "Process Tech",         "amara.diop",       "pass123", "offline", "LINE-7", "Process Control Room",  "a.diop@maridian.com"),
    ("Jake Morrison",    "Shift Engineer",       "jake.morrison",    "pass123", "online",  "LINE-7", "Engineering Bay",       "j.morrison@maridian.com"),
    # Plant-wide / management (no line assignment)
    ("Helen Cross",      "QA Manager",           "helen.cross",      "pass123", "online",  None,     "QA Office",             "h.cross@maridian.com"),
    ("Frank Russo",      "Shift Supervisor",     "frank.russo",      "pass123", "busy",    None,     "Supervisor Office",     "f.russo@maridian.com"),
    ("Iris Wong",        "B-Grade Coordinator",  "iris.wong",        "pass123", "online",  None,     "Warehouse B",           "i.wong@maridian.com"),
    ("Luca Romano",      "Account Manager",      "luca.romano",      "pass123", "offline", None,     "Sales Office",          "l.romano@maridian.com"),
    ("Sophia Grant",     "Food Safety Officer",  "sophia.grant",     "pass123", "online",  None,     "Food Safety Lab",       "s.grant@maridian.com"),
    ("Marcus Lee",       "Logistics Coord.",     "marcus.lee",       "pass123", "busy",    None,     "Dispatch Bay",          "m.lee@maridian.com"),
    ("Chloe Dupont",     "HR Manager",           "chloe.dupont",     "pass123", "online",  None,     "HR Office",             "c.dupont@maridian.com"),
    ("Derek Walsh",      "Safety Inspector",     "derek.walsh",      "pass123", "offline", None,     "Safety Office",         "d.walsh@maridian.com"),
    ("Amelia Scott",     "Data Analyst",         "amelia.scott",     "pass123", "online",  None,     "Analytics Office",      "a.scott@maridian.com"),
    ("Nathan Brooks",    "IT Support",           "nathan.brooks",    "pass123", "busy",    None,     "IT Room",               "n.brooks@maridian.com"),
]
cur.executemany(
    "INSERT OR IGNORE INTO users(name,role,username,password,availability,line_id,location,email) VALUES (?,?,?,?,?,?,?,?)",
    users,
)

# ── SEED: PROBLEMS (20 active quality incidents) ─────────────────────────────
_prod_info = {
    row[0]: {"name": row[1], "lines": json.loads(row[2]), "cust_names": json.loads(row[3])}
    for row in cur.execute("SELECT sku_id, name, line, customers FROM products")
}
_uid  = {row[0]: row[1] for row in cur.execute("SELECT username, id FROM users")}
_cid  = {row[0]: row[1] for row in cur.execute("SELECT name, customer_id FROM customers")}

# (sku_id, status, created_at, description)
PROB_TEMPLATES = [
    ("SKU-001","open",        "2026-05-26T06:12:00","Crack defect rate at 7.2%, exceeding Loblaws SLA of 5%. Oven temperature instability in Zone 3 suspected — maintenance ticket open."),
    ("SKU-009","resolved",    "2026-05-22T09:45:00","Size out-of-spec: 6.1% units overweight. Dough divider recalibrated; issue cleared after 2 consecutive passing batches."),
    ("SKU-014","in_progress", "2026-05-25T14:00:00","Underbake rate rising — 3.8% flagged by CV camera. Griddle surface temperature audit in progress; second thermocouple replaced."),
    ("SKU-020","open",        "2026-05-27T10:15:00","Burn marks detected on 5.6% of units. Steam injection valve partially blocked; engineer on-site for inspection."),
    ("SKU-041","resolved",    "2026-05-27T08:30:00","Shape variance resolved: rounder tension adjusted, test batch passed QC. Tim Hortons spec met."),
    ("SKU-048","resolved",    "2026-05-20T11:00:00","Burn marks at 8.0% in first oven zone. Deck temperature reduced by 10°C; all subsequent batches passed QC."),
    ("SKU-055","resolved",    "2026-05-25T07:15:00","Defect rate resolved: repack completed, all pallets cleared. Metro SLA restored."),
    ("SKU-063","resolved",    "2026-05-27T13:00:00","Missing topping resolved: coater nozzle cleared, seed coverage back to spec."),
    ("SKU-091","open",        "2026-05-28T06:00:00","Shape variance: 5.3% outside oval tolerance. Stretching arm pressure reading inconsistent. Sobeys SLA at risk if not resolved by next run."),
    ("SKU-097","resolved",    "2026-05-21T10:30:00","Contamination risk: garlic debris found in seal zone. Line halted, full clean-in-place completed; cleared by QA supervisor within 90 min."),
    ("SKU-104","in_progress", "2026-05-26T08:00:00","Size out-of-spec: 6.2% overweight. Portioning hopper spring tension recalibrated; monitoring next 3 batches before sign-off."),
    ("SKU-116","open",        "2026-05-28T07:00:00","Burn marks at 7.8%. Deck oven Zone 2 thermocouple fault suspected. Maintenance ticket open; currently running at 90% capacity."),
    ("SKU-122","resolved",    "2026-05-19T15:00:00","Topping adhesion failure: 9.1% units missing topping post-bake. Oil spray nozzle replaced; subsequent batch passed 100% visual inspection."),
    ("SKU-129","in_progress", "2026-05-24T09:00:00","Crack defects: 5.4% in pack. Proofing chamber humidity dropped below 75% RH. Humidifier serviced; monitoring ongoing."),
    ("SKU-141","open",        "2026-05-27T06:30:00","Shape variance: 5.0% non-round after proof. Loblaws SLA at threshold. Proof time extended 10 min — awaiting QC confirmation."),
    ("SKU-150","resolved",    "2026-05-23T12:00:00","Size out-of-spec: 7.3% underweight. Dough divider piston seal worn; replaced and recalibrated. Resolved after one validation batch."),
    ("SKU-158","in_progress", "2026-05-25T08:00:00","Seed coverage failure: 14% units under-seeded. Tim Hortons SLA breach imminent. Coating drum audit in progress; interim manual inspection added."),
    ("SKU-164","open",        "2026-05-28T05:45:00","Burn marks: 6.2% of units. Convection fan motor speed drop detected. Electrician on-site; batch yield at 78% while running diagnostics."),
    ("SKU-173","in_progress", "2026-05-26T11:00:00","Underbake defects: 4.9%. Oven door gasket seal degraded; replacement fitted, re-validation run of 2 batches underway before full restart."),
    ("SKU-181","open",        "2026-05-28T07:30:00","Lamination failure: 8.1% insufficient layers. Butter block temperature too high during lamination. Chiller set-point lowered; next run scheduled in 3 hrs."),
]

problems = []
for i, (sku, status, created_at, desc) in enumerate(PROB_TEMPLATES, start=1):
    p     = _prod_info[sku]
    line  = p["lines"][0]
    u_ids = [_uid[u] for u in LINE_USERS.get(line, []) if u in _uid]
    c_ids = [_cid[cn] for cn in p["cust_names"] if cn in _cid]
    problems.append((
        f"PROB-{i:03d}", sku, p["name"],
        json.dumps(u_ids), line, desc,
        json.dumps(c_ids), status, created_at,
    ))

cur.executemany(
    "INSERT INTO problems VALUES (?,?,?,?,?,?,?,?,?)",
    problems,
)

# ── SEED: DIST_ACTIONS ───────────────────────────────────────────────────────
# Distributor-facing responses — what customers/distributors should do per problem.
# (problem_id, name, work, quality)
DIST_ACTION_ROWS = [
    # PROB-001 — Crack defects, Loblaws SLA at risk
    ("PROB-001","Adjust Delivery Window",        "Push delivery date 3 days to allow defect rate to stabilise before shipment.",           "good"),
    ("PROB-001","Accept B-Grade Substitution",   "Take passing B-grade units at reduced price to maintain shelf supply continuity.",        "semigood"),
    ("PROB-001","Notify Retail Partners",        "Alert downstream stores of potential short supply; recommend reducing promotional volume.","semigood"),
    ("PROB-001","Hold Order and Escalate",       "Freeze order; escalate to FGF account manager for formal SLA breach notification.",      "bad"),
    # PROB-002 — Size out-of-spec, resolved
    ("PROB-002","Confirm Resumed Supply",        "Verify with FGF that divider is recalibrated and next batch meets weight spec.",          "good"),
    ("PROB-002","Accept Current Batch",          "Accept in-transit shipment; log weight deviation for internal QA records.",               "semigood"),
    ("PROB-002","Request Weight Certificate",    "Ask FGF for QA weight validation certificate before accepting next delivery.",            "semigood"),
    # PROB-003 — Underbake rate, in progress
    ("PROB-003","Request Expedited Reorder",     "Place expedited order for replacement units to cover gap while issue is resolved.",       "good"),
    ("PROB-003","Adjust Delivery Schedule",      "Push order window 2 days to allow griddle repair and validation before shipment.",        "semigood"),
    ("PROB-003","Source Interim from Alternate", "Temporarily source English muffins from backup supplier to cover shelf gap.",             "bad"),
    # PROB-004 — Burn marks, steam valve
    ("PROB-004","Delay Shipment 48 Hours",       "Request 48-hour shipment hold while FGF repairs steam injection valve.",                  "good"),
    ("PROB-004","Accept B-Grade at Discount",    "Accept burn-marked units at negotiated discount for foodservice or donation channel.",    "semigood"),
    ("PROB-004","Issue Substitution Notice",     "Notify partners of SKU substitution with equivalent product for the affected run.",       "semigood"),
    ("PROB-004","Cancel and Rebook",             "Cancel current PO; rebook for next scheduled production run — causes shelf gap.",        "bad"),
    # PROB-005 — Everything Bagel shape variance, resolved
    ("PROB-005","Confirm QC Clearance",          "Verify FGF QA sign-off on shape compliance before accepting next shipment.",              "good"),
    ("PROB-005","Accept Current Shipment",       "Accept batch; minor shape variance within secondary tolerance for this SKU.",             "semigood"),
    ("PROB-005","Request SLA Extension",         "Formally request short-term shape tolerance waiver from FGF for this order.",             "bad"),
    # PROB-006 — Burn marks resolved
    ("PROB-006","Proceed with Standard Order",   "Issue is resolved; proceed with normal delivery schedule and standard QC checks.",        "good"),
    ("PROB-006","Request QA Clearance Letter",   "Ask FGF for written QA clearance confirming deck temperature is back to spec.",           "semigood"),
    ("PROB-006","Increase Incoming Inspection",  "Add extra visual inspection on delivery receipt for next 2 shipments as precaution.",    "semigood"),
    # PROB-007 — Defect rate vs Metro SLA, resolved
    ("PROB-007","Resume Normal Order Cadence",   "Issue resolved; confirm repack cleared Metro SLA and resume standard PO schedule.",       "good"),
    ("PROB-007","Request Shortfall Credit",      "Claim credit for units lost to defects during the affected production window.",           "semigood"),
    ("PROB-007","Verify B-Grade Pallet Routing", "Confirm B-grade pallets are correctly routed away from Metro retail shelves.",            "semigood"),
    # PROB-008 — Missing topping, resolved
    ("PROB-008","Confirm Coater Clearance",      "Verify coater nozzle is cleared and seed coverage is back to spec before next order.",    "good"),
    ("PROB-008","Increase Incoming Seed Check",  "Add visual topping-coverage check on delivery receipt for next 2 shipments.",            "semigood"),
    ("PROB-008","Return Under-Seeded Units",     "Return any under-seeded units received in previous delivery for credit or replacement.",  "bad"),
    # PROB-009 — Naan shape variance, Sobeys SLA at risk
    ("PROB-009","Request Delivery Hold",         "Ask FGF to hold shipment until stretching arm is recalibrated and shape validated.",      "good"),
    ("PROB-009","Accept Variance with Discount", "Accept out-of-spec naan at reduced price; flag internally as cosmetic deviation.",        "semigood"),
    ("PROB-009","Notify Sobeys Category Mgr",    "Alert Sobeys category manager of potential shape variance on next naan delivery.",        "semigood"),
    ("PROB-009","Cancel Order for This Run",     "Cancel current PO; rebook for next run after FGF confirms stretcher fix.",               "bad"),
    # PROB-010 — Contamination risk, resolved
    ("PROB-010","Request CIP Completion Report", "Ask FGF for CIP swab results and QA sign-off before accepting any product from LINE-3.", "good"),
    ("PROB-010","Proceed with Standard Checks",  "Issue resolved; resume normal delivery with standard incoming allergen checks.",          "semigood"),
    ("PROB-010","Extend Incoming Hold Period",   "Place received LINE-3 product on 24-hour hold pending internal allergen verification.",   "semigood"),
    # PROB-011 — Naan size out-of-spec, in progress
    ("PROB-011","Request Weight Hold",           "Ask FGF to hold shipment until portioning hopper is validated across 3 batches.",         "good"),
    ("PROB-011","Accept Overweight Batch",       "Accept overweight units; adjust retail pricing label to reflect actual gram weight.",     "semigood"),
    ("PROB-011","Route to Foodservice Channel",  "Redirect overweight naan to foodservice accounts where exact gram weight is flexible.",   "semigood"),
    ("PROB-011","Return and Rebook",             "Reject overweight shipment; rebook once FGF confirms hopper recalibration.",             "bad"),
    # PROB-012 — Flatbread burn marks, thermocouple
    ("PROB-012","Delay Order 3 Days",            "Request 3-day delivery extension while FGF replaces Zone 2 thermocouple on LINE-5.",      "good"),
    ("PROB-012","Accept B-Grade Flatbread",      "Accept burn-marked units at discount for foodservice or wholesale accounts.",             "semigood"),
    ("PROB-012","Source Interim Flatbread",      "Temporarily source flatbread from alternate FGF SKU or backup supplier.",                 "bad"),
    # PROB-013 — Topping adhesion failure, resolved
    ("PROB-013","Confirm Nozzle Replacement",    "Verify FGF replaced oil spray nozzle and last batch passed 100% visual inspection.",      "good"),
    ("PROB-013","Accept with Incoming Check",    "Accept next shipment with topping-coverage spot check on delivery receipt.",              "semigood"),
    ("PROB-013","Request Batch QA Certificate",  "Ask FGF for QA certificate confirming topping adhesion is back to spec.",                 "semigood"),
    # PROB-014 — Crack defects, humidity
    ("PROB-014","Request Delivery Delay",        "Push delivery 2 days to allow humidifier to be serviced and validated on LINE-5.",        "good"),
    ("PROB-014","Accept B-Grade Flatbread",      "Accept cracked units at discount for foodservice channel where appearance is secondary.", "semigood"),
    ("PROB-014","Reduce Order Volume",           "Reduce this PO by 20% to match lower yield while defect rate is elevated.",              "semigood"),
    ("PROB-014","Cancel and Rebook",             "Cancel PO; rebook for next production run after humidity issue is fully resolved.",      "bad"),
    # PROB-015 — Brioche Slider Bun shape variance, Loblaws
    ("PROB-015","Request 48-Hour Hold",          "Ask FGF to hold shipment while proof time is extended and shape compliance confirmed.",    "good"),
    ("PROB-015","Accept with Shelf Notice",      "Accept batch; flag non-round buns as cosmetic variance — inform store staff.",           "semigood"),
    ("PROB-015","Route to Tim Hortons Instead",  "Redirect non-conforming Loblaws buns to Tim Hortons foodservice channel.",               "semigood"),
    ("PROB-015","Return Full Pallet",            "Reject shipment if shape variance exceeds Loblaws secondary tolerance threshold.",        "bad"),
    # PROB-016 — Ciabatta Roll underweight, resolved
    ("PROB-016","Confirm Divider Recalibration", "Verify FGF divider is recalibrated to 80 g ±4 g before placing next order.",             "good"),
    ("PROB-016","Accept with Price Adjustment",  "Accept underweight rolls with proportional price credit applied to this PO.",             "semigood"),
    ("PROB-016","Request QA Validation Report",  "Ask FGF for post-repair validation batch results before resuming standard orders.",       "semigood"),
    # PROB-017 — Seed coverage, Tim Hortons SLA
    ("PROB-017","Request Drum Repair Confirmation","Hold PO until FGF confirms coating drum is validated at ≥90% seed coverage.",          "good"),
    ("PROB-017","Accept with Incoming Seed Check","Accept delivery with manual seed-coverage spot check on each received tray.",           "semigood"),
    ("PROB-017","Negotiate SLA Tolerance Window","Request short-term seed-coverage variance from Tim Hortons QA team.",                    "semigood"),
    ("PROB-017","Reject and Source Alternate",   "Reject under-seeded batch; source buns from backup supplier for this week's orders.",   "bad"),
    # PROB-018 — Cheese Bun burn marks, fan motor
    ("PROB-018","Delay Delivery 48 Hours",       "Request 48-hour hold while FGF diagnoses and replaces convection fan motor.",            "good"),
    ("PROB-018","Accept B-Grade at Discount",    "Accept burn-marked cheese buns at reduced rate for foodservice or staff canteen use.",   "semigood"),
    ("PROB-018","Reduce PO Volume",              "Reduce order by 30% to match 78% batch yield while fan issue is unresolved.",            "semigood"),
    ("PROB-018","Cancel and Rebook",             "Cancel current PO; rebook once fan motor is replaced and batch yield is restored.",     "bad"),
    # PROB-019 — Sub Roll underbake, door gasket
    ("PROB-019","Wait for Validation Batch",     "Hold PO until FGF completes 2-batch validation run post door-gasket replacement.",       "good"),
    ("PROB-019","Accept with Internal Bake Test","Accept delivery; run internal doneness spot-check on 5% of received units.",            "semigood"),
    ("PROB-019","Reduce Order and Monitor",      "Reduce PO by 25%; monitor next delivery for underbake before restoring full volume.",    "semigood"),
    ("PROB-019","Source Rolls from Alternate",   "Temporarily source sub rolls from backup supplier while FGF re-validates oven.",         "bad"),
    # PROB-020 — Croissant lamination failure
    ("PROB-020","Request Next-Run Booking",      "Cancel current order; rebook for next croissant run once butter temperature is stable.", "good"),
    ("PROB-020","Accept B-Grade Croissants",     "Accept lamination-deficient croissants at steep discount for in-store bakery use.",      "semigood"),
    ("PROB-020","Notify Retail Partners",        "Alert partners of croissant availability gap; suggest pain au chocolat substitution.",   "semigood"),
    ("PROB-020","Emergency Source Alternate",    "Source croissants from alternate bakery supplier — higher cost, unknown QA standard.",   "bad"),
]

cur.executemany(
    "INSERT INTO dist_actions(problem_id,name,work,quality) VALUES (?,?,?,?)",
    DIST_ACTION_ROWS,
)

# ── SEED: INVOLVED_CUSTOMERS ─────────────────────────────────────────────────
# Build customer lookup: name → (location, importance)
_cust_info = {
    row[0]: (row[1], row[2])
    for row in cur.execute("SELECT name, location, importance FROM customers")
}

# Build product → customers map: sku_id → JSON customer name list
_prod_custs = {
    row[0]: json.loads(row[1])
    for row in cur.execute("SELECT sku_id, customers FROM products")
}

_BASE_DATE = datetime(2026, 5, 28)

inv_custs = []
for prob_id, sku_id in cur.execute("SELECT problem_id, sku_id FROM problems"):
    for cname in _prod_custs.get(sku_id, []):
        if cname in _cust_info:
            location, importance = _cust_info[cname]
            # closer deadline for high-importance customers, further for low
            if importance == "high":
                days_ahead = random.randint(2, 7)
            elif importance == "mid":
                days_ahead = random.randint(5, 14)
            else:
                days_ahead = random.randint(10, 21)
            deadline = (_BASE_DATE + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
            inv_custs.append((prob_id, cname, deadline, location, importance))

cur.executemany(
    "INSERT INTO involved_customers(problem_id,name,deadline,station,priority) VALUES (?,?,?,?,?)",
    inv_custs,
)

# ── SEED: NOTIFY_PEOPLE ──────────────────────────────────────────────────────
_ONCALL_ROLES  = {"line supervisor","shift supervisor","qa lead","qa manager","plant manager"}
_PRIMARY_ROLES = {"quality inspector","qa inspector","food safety officer",
                  "production coord.","shift engineer","b-grade coordinator",
                  "process tech","maintenance tech"}

def _responsibility(role: str) -> str:
    rl = role.lower()
    if rl in _ONCALL_ROLES:  return "oncall"
    if rl in _PRIMARY_ROLES: return "primary"
    return "secondary"

# build user lookups: id → (name, role, location) and id → availability
_notify_user = {
    row[0]: (row[1], row[2], row[3])
    for row in cur.execute("SELECT id, name, role, availability FROM users")
}

notify = []
for prob_id, users_json in cur.execute("SELECT problem_id, users FROM problems"):
    for uid in json.loads(users_json):
        if uid in _notify_user:
            name, role, avail = _notify_user[uid]
            notify.append((prob_id, name, role, avail, _responsibility(role)))

cur.executemany(
    "INSERT INTO notify_people(problem_id,name,role,availability,responsibility) VALUES (?,?,?,?,?)",
    notify,
)

# ── SEED: ACTIONS ────────────────────────────────────────────────────────────
# (problem_id, name, work, quality)
ACTION_ROWS = [
    # PROB-001 — Crack defects, oven temp instability
    ("PROB-001","Recalibrate Oven Zone 3",       "Adjust Zone 3 to 218°C; validate with thermocouple probe before next batch.",                  "good"),
    ("PROB-001","Increase QC Sampling Rate",     "Double CV camera sampling on LINE-1 until defect rate returns below 5% SLA.",                  "semigood"),
    ("PROB-001","Repack as B-Grade",             "Sort cracked units; repack conforming ones as B-grade for Bulk Barn fulfilment.",               "semigood"),
    ("PROB-001","Halt and Deep-Inspect Line",    "Stop LINE-1 for full oven inspection; resume only after QA sign-off.",                          "bad"),
    # PROB-002 — Size out-of-spec overweight, resolved
    ("PROB-002","Recalibrate Dough Divider",     "Set divider to 57 g ±3 g; run 50-unit weight validation before full restart.",                  "good"),
    ("PROB-002","Increase Weight-Check Freq.",   "Sample every 20th unit on the line scale for the remainder of shift.",                          "semigood"),
    ("PROB-002","Accept Weight Variance",        "Log deviation and ship within secondary ±8% tolerance for current batch only.",                  "bad"),
    # PROB-003 — Underbake rate, griddle thermocouple
    ("PROB-003","Replace Griddle Thermocouple",  "Install new thermocouple on Zone 2; verify temperature uniformity before restart.",             "good"),
    ("PROB-003","Extend Bake Time 30 Seconds",   "Temporarily increase bake time as interim while replacement thermocouple is sourced.",          "semigood"),
    ("PROB-003","Add Manual Colour Check",       "Assign operator to check colour on every 10th unit until thermocouple is replaced.",            "semigood"),
    ("PROB-003","Scrap Current Batch",           "Dispose of in-progress batch to prevent underbaked units from reaching packaging.",             "bad"),
    # PROB-004 — Burn marks, steam injection valve
    ("PROB-004","Repair Steam Injection Valve",  "Replace blocked valve; run empty oven cycle to verify steam distribution before restart.",      "good"),
    ("PROB-004","Lower Oven Temp by 10°C",       "Reduce to 210°C as interim to reduce surface burning while valve is repaired.",                 "semigood"),
    ("PROB-004","Divert to B-Grade",             "Route burn-marked batch to Second Harvest as B-grade donation channel.",                        "semigood"),
    ("PROB-004","Scrap Affected Batch",          "Dispose of burn-marked units; resume only after valve repair is confirmed.",                    "bad"),
    # PROB-005 — Everything Bagel shape variance, resolved
    ("PROB-005","Tune Rounder Tension",          "Adjust rounder spring to 4.2 N·m; validate on 30-unit sample before full run.",                 "good"),
    ("PROB-005","Manual Shape Check at Exit",    "Assign operator to visual-check every 20th bagel off the rounder for roundness.",               "semigood"),
    ("PROB-005","Ship with Logged Variance",     "Accept minor variance and ship; document deviation against Tim Hortons spec.",                  "bad"),
    # PROB-006 — Burn marks 8%, deck temp
    ("PROB-006","Reduce Deck Temperature",       "Lower Zone 1 deck by 10°C to 220°C; revalidate colour score with QA.",                         "good"),
    ("PROB-006","Increase Inter-Batch Cooling",  "Add 3-minute cooling cycle between batches to prevent deck heat buildup.",                      "semigood"),
    ("PROB-006","Adjust CV Colour Threshold",    "Tune camera burn threshold only — risks masking real defects without fixing root cause.",        "bad"),
    # PROB-007 — Defect rate vs Metro SLA, repack
    ("PROB-007","Repack as B-Grade",             "Sort non-conforming units into B-grade trays; fulfil Metro order with passing units only.",     "good"),
    ("PROB-007","Extend Production Run",         "Run 500 additional units to offset defect volume and meet Metro order quantity.",               "semigood"),
    ("PROB-007","Request SLA Waiver from Metro", "Contact Metro account manager for a short-term defect tolerance increase.",                     "semigood"),
    ("PROB-007","Hold Shipment for Re-Inspect",  "Quarantine full batch; 100% re-inspect before any release decision.",                          "bad"),
    # PROB-008 — Missing topping, coater nozzle clogged
    ("PROB-008","Clean Coater Nozzle",           "Disassemble and flush nozzle; run 10-unit seed coverage test before full restart.",             "good"),
    ("PROB-008","Manual Seeding Station",        "Assign operator to hand-seed product while coater nozzle is being cleared.",                   "semigood"),
    ("PROB-008","Re-seed Affected Units",        "Return flagged units through coater for a second pass after nozzle is cleared.",               "semigood"),
    ("PROB-008","Ship Without Full Topping",     "Release batch with reduced topping; log as cosmetic deviation — SLA risk.",                    "bad"),
    # PROB-009 — Naan shape variance, stretching arm
    ("PROB-009","Recalibrate Stretching Arm",    "Adjust arm pressure to 2.8 bar; verify oval shape on 20-unit sample run.",                     "good"),
    ("PROB-009","Manual Stretch Interim",        "Hand-stretch naan to spec while stretcher is serviced; slower but shape-controlled.",          "semigood"),
    ("PROB-009","Notify Sobeys of Variance",     "Alert Sobeys account manager; confirm if current shape is within secondary tolerance.",         "semigood"),
    ("PROB-009","Scrap Out-of-Spec Units",       "Remove visibly non-oval naans before packaging — protects SLA but causes high yield loss.",    "bad"),
    # PROB-010 — Contamination risk, CIP completed
    ("PROB-010","Full Clean-In-Place (CIP)",     "Run CIP cycle on LINE-3 seal zone; swab-test before restart. Required QA protocol.",           "good"),
    ("PROB-010","Extend Post-CIP Hold",          "Hold line 30 min after CIP for swab results before resuming any production.",                  "semigood"),
    ("PROB-010","Increase Allergen Monitoring",  "Add mid-shift allergen swab check for remainder of week as preventive measure.",               "semigood"),
    # PROB-011 — Naan size out-of-spec overweight
    ("PROB-011","Recalibrate Portioning Hopper", "Adjust hopper gate by -2 mm; validate on 30-unit weight sample before resuming.",              "good"),
    ("PROB-011","Add Inline Weight Scale",       "Install temporary scale after divider to catch overweight units in real time.",                 "semigood"),
    ("PROB-011","Reclassify as Bulk Product",    "Route overweight units to bulk-tray format; fulfil institutional foodservice orders.",          "semigood"),
    ("PROB-011","Ship at Current Weight",        "Log deviation and ship within ±8% secondary tolerance — risk of customer complaint.",          "bad"),
    # PROB-012 — Flatbread burn marks, thermocouple fault
    ("PROB-012","Replace Zone 2 Thermocouple",  "Install replacement; run empty deck cycle at 260°C to verify uniform heat before restart.",    "good"),
    ("PROB-012","Reduce Deck to 250°C",          "Lower bake temp as interim to reduce burn rate while thermocouple repair is pending.",         "semigood"),
    ("PROB-012","Divert to LINE-4",              "Temporarily shift flatbread run to LINE-4 while LINE-5 deck is being repaired.",               "semigood"),
    ("PROB-012","Continue at Reduced Capacity",  "Run at 90% with elevated burn rate until shift end — SLA breach risk.",                       "bad"),
    # PROB-013 — Topping adhesion failure, nozzle replaced
    ("PROB-013","Replace Oil Spray Nozzle",      "Swap blocked nozzle; verify spray pattern covers ≥95% of flatbread surface.",                  "good"),
    ("PROB-013","Manual Oil Application",        "Brush oil on product by hand as interim until nozzle replacement is fitted.",                  "semigood"),
    ("PROB-013","Re-apply Topping Post-Bake",    "Pass affected batch through manual topping rework station — extra labour cost.",               "bad"),
    # PROB-014 — Crack defects, humidity drop
    ("PROB-014","Service Proofing Humidifier",   "Refill and service humidifier; set to 80% RH, hold 20 min before restarting line.",            "good"),
    ("PROB-014","Extend Proofing Time 10 Min",   "Compensate for low humidity with longer proof to reduce surface cracking.",                    "semigood"),
    ("PROB-014","Increase Dough Hydration 1%",   "Add 1% water to mix to reduce cracking risk until humidifier is fixed.",                      "semigood"),
    ("PROB-014","Route Current Batch to B-Grade","Divert cracked units to B-grade; restart only after humidifier is serviced.",                 "bad"),
    # PROB-015 — Brioche Slider Bun shape variance
    ("PROB-015","Extend Proof Time 10 Minutes",  "Allow extra proofing to achieve rounder shape; monitor expansion before bake.",                "good"),
    ("PROB-015","Adjust Moulder Pressure",       "Reduce moulding pressure by 5% to allow more natural round expansion during proof.",          "semigood"),
    ("PROB-015","Notify Loblaws Account Mgr",    "Alert Loblaws of minor shape variance; confirm whether within secondary tolerance.",           "semigood"),
    ("PROB-015","Repack as Foodservice Singles",  "Repack non-conforming buns as singles for Tim Hortons foodservice — yield loss.",             "bad"),
    # PROB-016 — Ciabatta Roll underweight, divider seal
    ("PROB-016","Replace Divider Piston Seal",   "Swap worn seal; recalibrate divider to 80 g ±4 g; run 50-unit validation batch.",             "good"),
    ("PROB-016","Run Post-Repair Validation",    "Produce 100-unit test run post-repair; confirm weight consistency before full restart.",       "semigood"),
    ("PROB-016","Ship Within Secondary Spec",    "Log underweight deviation; ship to foodservice channel within ±8% tolerance.",                "bad"),
    # PROB-017 — Seed coverage failure, coating drum
    ("PROB-017","Audit and Repair Coating Drum", "Inspect drum paddles; clean and replace worn parts before returning to full speed.",           "good"),
    ("PROB-017","Deploy Manual Seed Station",    "Two operators hand-seed buns temporarily; slower pace but coverage guaranteed.",              "semigood"),
    ("PROB-017","Alert Tim Hortons Account Mgr", "Notify customer of coverage issue; request short-term variance before SLA breach.",           "semigood"),
    ("PROB-017","Hold Shipment Pending Repair",  "Quarantine batch; release only after drum is validated at ≥90% seed coverage.",               "bad"),
    # PROB-018 — Cheese Bun burn marks, fan motor
    ("PROB-018","Inspect and Replace Fan Motor", "Run motor diagnostics; replace if speed deviation >5% from set-point.",                       "good"),
    ("PROB-018","Reduce Bake Temp by 8°C",       "Lower convection oven to 182°C as interim to reduce burn rate while fan is repaired.",        "semigood"),
    ("PROB-018","Increase Visual Inspection",    "Sample every 15th unit for colour score while fan issue remains unresolved.",                  "semigood"),
    ("PROB-018","Scrap Affected Batch",          "Dispose of burn-marked units; resume only after fan motor is repaired and validated.",         "bad"),
    # PROB-019 — Sub Roll underbake, door gasket
    ("PROB-019","Replace Oven Door Gasket",      "Install new door seal; run empty oven validation at 190°C before restarting production.",     "good"),
    ("PROB-019","Increase Bake Time 2 Minutes",  "Compensate for heat loss through degraded seal; set to 16 min until seal is replaced.",       "semigood"),
    ("PROB-019","Run Post-Repair Validation",    "Produce 50-unit test run post-repair; confirm internal temp ≥88°C before full restart.",      "semigood"),
    ("PROB-019","Manual Doneness Check",         "Assign operator to break-test every 20th roll for doneness while seal repair is pending.",    "bad"),
    # PROB-020 — Croissant lamination failure, butter temp
    ("PROB-020","Lower Chiller Set-Point",       "Reduce butter block chiller to 14°C; rest dough 30 min before next lamination pass.",         "good"),
    ("PROB-020","Add Rest Between Folds",        "Insert 15-minute chill rest between each book-fold to prevent butter smearing.",              "semigood"),
    ("PROB-020","Relaminate Remaining Dough",    "Return unbaked dough blocks to lamination now that temperature is corrected.",                "semigood"),
    ("PROB-020","Scrap Over-Tempered Dough",     "Dispose of current batch; start fresh with corrected butter temperature.",                    "bad"),
]

cur.executemany(
    "INSERT INTO actions(problem_id,name,work,quality) VALUES (?,?,?,?)",
    ACTION_ROWS,
)

# ── SEED: INVOLVED_PEOPLE ───────────────────────────────────────────────────
_HIGH_ROLES = {"line supervisor","shift supervisor","qa lead","qa manager","plant manager"}
_LOW_ROLES  = {"maintenance tech","process tech","it support","data analyst",
               "hr manager","safety inspector"}

def _priority(role: str) -> str:
    rl = role.lower()
    if rl in _HIGH_ROLES: return "high"
    if rl in _LOW_ROLES:  return "low"
    return "mid"

# build user lookup: id → (name, role, location)
_user_by_id = {
    row[0]: (row[1], row[2], row[3])
    for row in cur.execute("SELECT id, name, role, location FROM users")
}

involved = []
for prob_id, users_json in cur.execute("SELECT problem_id, users FROM problems"):
    for uid in json.loads(users_json):
        if uid in _user_by_id:
            name, role, station = _user_by_id[uid]
            involved.append((prob_id, name, role, station, _priority(role)))

cur.executemany(
    "INSERT INTO involved_people(problem_id,name,role,station,priority) VALUES (?,?,?,?,?)",
    involved,
)

# ── SEED: LINE_STATUS ────────────────────────────────────────────────────────
# A line is 'need_action' if it has any open or in_progress problem.
_active_lines = {
    row[0] for row in cur.execute(
        "SELECT DISTINCT line_id FROM problems WHERE status != 'resolved'"
    )
}
ALL_LINES = ["LINE-1", "LINE-2", "LINE-3", "LINE-4", "LINE-5", "LINE-6", "LINE-7"]
cur.executemany(
    "INSERT INTO line_status VALUES (?,?)",
    [(line, "need_action" if line in _active_lines else "safe") for line in ALL_LINES],
)

db.commit()
db.close()
print("✅ sentinel.db created successfully")

# ── SANITY CHECK ─────────────────────────────────────────────────────────────
db2 = sqlite3.connect(DB_PATH)
db2.row_factory = sqlite3.Row
for table in ["products", "customers", "customer_specs", "batches", "qc_results", "decision_log", "users", "problems", "actions", "dist_actions", "involved_customers", "notify_people", "involved_people", "line_status"]:
    count = db2.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table:<20} {count:>3} rows")
db2.close()
