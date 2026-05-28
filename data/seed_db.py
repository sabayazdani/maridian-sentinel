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

db.commit()
db.close()
print("✅ sentinel.db created successfully")

# ── SANITY CHECK ─────────────────────────────────────────────────────────────
db2 = sqlite3.connect(DB_PATH)
db2.row_factory = sqlite3.Row
for table in ["products", "customers", "customer_specs", "batches", "qc_results", "decision_log", "users"]:
    count = db2.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table:<20} {count:>3} rows")
db2.close()
