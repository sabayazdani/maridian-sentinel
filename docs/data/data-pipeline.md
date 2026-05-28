# FGF Sentinel — Data Pipeline & Dataset Reference

**Last updated:** 2026-05-28  
**Author:** Bahar Oveis Gharan  
**Database:** `data/sentinel.db` (SQLite 3)  
**Seed script:** `data/seed_db.py`  
**Schema definition:** `api/db/schema.sql`

---

## 1. Overview

FGF Sentinel is an agentic AI decision-support system for food manufacturing production lines. The database is the single source of truth for:

- **Production state** — live batches, QC defect events, agent decisions
- **Reference data** — products (200 SKUs), customers (6 accounts), plant users (50 staff)
- **Incident management** — problems per line, recommended actions, involved people
- **UI data** — pre-computed tables that power each tab in the Line Detail and Distributor Detail pages

The database is SQLite. All list/array fields are stored as JSON strings (`TEXT` columns). Foreign keys are enforced via `PRAGMA foreign_keys = ON`. The seed script is **idempotent** — it drops all tables in reverse FK order and rebuilds from scratch every run.

---

## 2. Data Pipeline Architecture

```
CV Camera (computer vision)
        │
        ▼
  qc_results  ◄──────────────────────────────┐
  (append-only, one row per defect event)    │
        │                                     │
        ▼                                     │
  5-Agent Chain (Python / FastAPI)           │
  ┌─────────────────────────────────┐        │
  │ 1. Triage Agent                 │        │
  │ 2. Options Generator            │        │
  │ 3. Scorer Agent                 │        │
  │ 4. Decision Agent               │        │
  │ 5. Recovery Planner             │        │
  └─────────────────────────────────┘        │
        │                                     │
        ▼                                     │
  decision_log ◄── reads ── batches ──────────┘
  (append-only, one row per recommendation)

  Reference tables (static, seeded once):
  products ─── customer_specs ─── customers
      │                               │
      └─── batches ───────────────────┘
      │
      └─── problems ──┬── actions
                      ├── dist_actions
                      ├── involved_people
                      ├── involved_customers
                      └── notify_people

  Derived tables (computed from problems at seed time):
  line_status  (one row per line, 'safe' | 'need_action')
```

**Data flow summary:**

1. CV camera fires a defect event → row appended to `qc_results`
2. Agent chain reads `batches`, `customer_specs`, `products` to assess severity
3. Agent writes recommendation → row appended to `decision_log`
4. Plant supervisor accepts/overrides → `decision_log.status` updated
5. `batches.defect_qty` and `batches.status` updated in real time
6. Front-end streams updates via SSE from `/api/stream/{batch_id}`

---

## 3. Tables — Reference Data

### 3.1 `products` — 200 rows

The product catalogue. One row per SKU. Never changes during a production shift.

| Column | Type | Description |
|---|---|---|
| `sku_id` | TEXT PK | e.g. `SKU-001` |
| `name` | TEXT | Product display name |
| `category` | TEXT | `muffin` / `bagel` / `naan` / `flatbread` / `bun` / `croissant` / `wrap` / `pita` |
| `shape` | TEXT | `round` / `oval` / `rectangular` / `irregular` |
| `weight_target_g` | REAL | Target weight in grams |
| `weight_tolerance_g` | REAL | Allowed deviation in grams |
| `pack_format` | TEXT | `6-pack` / `12-pack` / `24-pack` / `bulk-tray` / `single` / `8-pack` / etc. |
| `ingredients` | TEXT | JSON array of ingredient strings |
| `line` | TEXT | JSON array of line IDs (e.g. `["LINE-1","LINE-3"]`) |
| `customers` | TEXT | JSON array of customer names |
| `users_involved` | TEXT | JSON array of usernames assigned to those lines |
| `production_desc` | TEXT | How the product is manufactured (process description) |
| `daily_production_qty` | INTEGER | Target units per day |
| `price_per_unit_cad` | REAL | Unit price in CAD |

**SKU ranges by category:**

| Range | Category | Count |
|---|---|---|
| SKU-001 – SKU-040 | English Muffins | 40 |
| SKU-041 – SKU-090 | Bagels | 50 |
| SKU-091 – SKU-115 | Naan | 25 |
| SKU-116 – SKU-140 | Flatbreads | 25 |
| SKU-141 – SKU-180 | Buns & Rolls | 40 |
| SKU-181 – SKU-200 | Specialty (croissants, wraps, pita) | 20 |

**Sample rows:**

```
sku_id   name                        category  shape  weight_g  pack_format  qty/day  price
SKU-001  Classic English Muffin      muffin    round  57.0      6-pack       14400    $1.20
SKU-002  Whole Wheat English Muffin  muffin    round  59.0      6-pack       13200    $1.30
SKU-041  Everything Bagel            bagel     round  105.0     6-pack       12000    $1.80
SKU-091  Garlic Naan Large           naan      oval   130.0     4-pack        7200    $2.10
SKU-141  Brioche Slider Bun          bun       round  40.0      12-pack      12000    $2.40
SKU-181  Plain Croissant             croissant irregular 55.0  4-pack        6000    $2.80
```

---

### 3.2 `customers` — 6 rows

Customer accounts. One row per account. Never changes during a shift.

| Column | Type | Description |
|---|---|---|
| `customer_id` | TEXT PK | e.g. `CUST-001` |
| `name` | TEXT | Account name |
| `type` | TEXT | `retail` / `foodservice` / `wholesale` |
| `products` | TEXT | JSON array of SKU IDs this customer buys |
| `location` | TEXT | City, province |
| `importance` | TEXT | `high` / `mid` / `low` (CHECK constraint) |

**All rows:**

| ID | Name | Type | Location | Importance | SKUs |
|---|---|---|---|---|---|
| CUST-001 | Loblaws | retail | Brampton, ON | high | 111 |
| CUST-002 | Tim Hortons | foodservice | Toronto, ON | high | 46 |
| CUST-003 | Metro | retail | Toronto, ON | high | 158 |
| CUST-004 | Sobeys | retail | Mississauga, ON | mid | 72 |
| CUST-005 | Bulk Barn | wholesale | Burlington, ON | mid | 34 |
| CUST-006 | Second Harvest | wholesale | Toronto, ON | low | 16 |

---

### 3.3 `customer_specs` — 13 rows

Contract SLA table. One row per customer × SKU combination. Drives agent decisions.

| Column | Type | Description |
|---|---|---|
| `spec_id` | INTEGER PK | Auto-increment |
| `customer_id` | TEXT FK | → `customers.customer_id` |
| `sku_id` | TEXT FK | → `products.sku_id` |
| `max_defect_pct` | REAL | Max allowed defect rate (e.g. `0.05` = 5%) |
| `repack_approved` | INTEGER | `1` = repack into alternate format allowed |
| `b_grade_approved` | INTEGER | `1` = B-grade routing allowed |

**Sample rows:**

```
spec_id  customer_id  sku_id   max_defect_pct  repack  b_grade
1        CUST-001     SKU-001  0.04            1       0       ← Loblaws, 4% SLA, repack OK
2        CUST-001     SKU-002  0.04            1       0
3        CUST-001     SKU-004  0.03            0       0       ← tightest SLA, no repack
4        CUST-002     SKU-003  0.10            1       1       ← Tim Hortons, relaxed 10%
5        CUST-002     SKU-006  0.08            1       1
```

---

### 3.4 `users` — 50 rows

Plant staff. Used for Involved People, Notify tab, and login.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `name` | TEXT | Full name |
| `role` | TEXT | Job title |
| `username` | TEXT UNIQUE | Login handle |
| `password` | TEXT | Plain text `pass123` (demo only) |
| `availability` | TEXT | `online` / `busy` / `offline` (CHECK) |
| `line_id` | TEXT | NULL for plant-wide roles |
| `location` | TEXT | Physical zone (e.g. `Zone 3 — Oven`) |
| `email` | TEXT UNIQUE | `@maridian.com` address |

**Line assignments:**

| Line | Users (5 each) |
|---|---|
| LINE-1 | nina.torres, ben.adeyemi, grace.park, omar.sharif, lily.chen |
| LINE-2 | sarah.mitchell, james.okafor, priya.nair, carlos.mendes, aisha.diallo |
| LINE-3 | marcus.webb, fatima.hassan, ivan.petrov, sandra.kim, leo.fontaine |
| LINE-4 | rachel.stone, david.osei, anna.korev, patrick.dunn, zara.ahmed |
| LINE-5 | chris.nakamura, diana.flores, erik.svensson, tina.boateng, hugo.bernard |
| LINE-6 | layla.mansour, samuel.tremblay, nadia.volkov, kevin.obrien, yuki.tanaka |
| LINE-7 | andre.dubois, mia.johansson, ben.carter, amara.diop, jake.morrison |
| Plant-wide | 15 staff (plant manager, QA manager, HR, safety, logistics, IT, etc.) |

**Sample rows:**

```
id  name            role              username        availability  line_id  location
1   Sarah Mitchell  Line Supervisor   sarah.mitchell  online        LINE-2   Zone 3 — Oven
2   James Okafor    Quality Inspector james.okafor    online        LINE-2   QA Station 2
3   Priya Nair      Maintenance Tech  priya.nair      busy          LINE-2   LINE-2 Mechanical
4   Carlos Mendes   Production Coord. carlos.mendes   online        LINE-2   Control Room
5   Dana Kowalski   Food Safety Off.  dana.kowalski   offline       NULL     Food Safety Lab
```

---

## 4. Tables — Live Production Data

### 4.1 `batches` — 4 rows (grows during operation)

Live production run ledger. One row per active batch. Updated every CV event.

| Column | Type | Description |
|---|---|---|
| `batch_id` | TEXT PK | e.g. `BATCH-001` |
| `sku_id` | TEXT FK | → `products.sku_id` |
| `customer_id` | TEXT FK | → `customers.customer_id` |
| `line_id` | TEXT | `LINE-1` … `LINE-7` |
| `target_qty` | INTEGER | Planned production quantity |
| `produced_qty` | INTEGER | Units produced so far |
| `defect_qty` | INTEGER | Defective units detected by CV |
| `status` | TEXT | `in_progress` / `at_risk` / `in_recovery` / `completed` / `failed` |
| `started_at` | TEXT | ISO 8601 timestamp |
| `expected_completion` | TEXT | ISO 8601 timestamp |

**Key metric the agent monitors:**
```
defect_rate = ROUND(100.0 * defect_qty / produced_qty, 2)
SLA breach  = defect_rate > customer_specs.max_defect_pct * 100
```

**All seeded rows:**

```
batch_id   sku_id   customer_id  line_id  target  produced  defects  status
BATCH-001  SKU-001  CUST-001     LINE-1   2400    2100      72       in_progress
BATCH-002  SKU-003  CUST-002     LINE-2   1800    900       81       in_progress
BATCH-003  SKU-004  CUST-001     LINE-3   3000    1400      56       in_progress
BATCH-004  SKU-005  CUST-003     LINE-1   1200    1200      62       completed
```

---

### 4.2 `qc_results` — 273 rows (append-only, grows continuously)

One row per defect event detected by the CV camera. Never updated.

| Column | Type | Description |
|---|---|---|
| `result_id` | INTEGER PK | Auto-increment |
| `batch_id` | TEXT FK | → `batches.batch_id` |
| `sku_id` | TEXT FK | Denormalised for fast per-SKU queries |
| `timestamp` | TEXT | ISO 8601 timestamp |
| `defect_type` | TEXT | `crack` / `burn_mark` / `shape_variance` / `size_out_of_spec` / `contamination` / `missing_topping` / `underbaked` |
| `severity` | TEXT | `cosmetic` / `functional` / `food_safety` |
| `confidence_score` | REAL | CV model confidence 0.0–1.0 |

**Sample rows:**

```
result_id  batch_id   sku_id   timestamp             defect_type      severity   confidence
1          BATCH-001  SKU-001  2026-05-27T06:29:00   shape_variance   cosmetic   0.83
2          BATCH-001  SKU-001  2026-05-27T06:58:00   shape_variance   cosmetic   0.80
3          BATCH-001  SKU-001  2026-05-27T06:23:00   size_out_of_spec cosmetic   0.79
```

---

### 4.3 `decision_log` — 3 rows (append-only, grows per agent recommendation)

Every agent recommendation, with full reasoning. Human overrides are new rows, never edits.

| Column | Type | Description |
|---|---|---|
| `decision_id` | INTEGER PK | Auto-increment |
| `batch_id` | TEXT FK | → `batches.batch_id` |
| `recommended_action` | TEXT | `continue` / `warn` / `repack` / `route_b_grade` / `extend_run` / `escalate` / `scrap` |
| `reasoning` | TEXT | Plain-language explanation for QA review |
| `status` | TEXT | `pending` / `accepted` / `overridden` / `expired` |
| `created_at` | TEXT | ISO 8601 timestamp |

**All seeded rows:**

```
decision_id  batch_id   action      status    created_at
1            BATCH-002  extend_run  pending   2026-05-27T08:15:00
2            BATCH-003  escalate    accepted  2026-05-27T09:05:00
3            BATCH-004  repack      accepted  2026-05-27T05:00:00
```

---

## 5. Tables — Incident Management

### 5.1 `problems` — 20 rows

Active and historical quality incidents on the production floor. One row per incident.

| Column | Type | Description |
|---|---|---|
| `problem_id` | TEXT PK | e.g. `PROB-001` |
| `sku_id` | TEXT FK | → `products.sku_id` |
| `product_name` | TEXT | Denormalised for fast reads |
| `users` | TEXT | JSON array of user IDs (integer) assigned to the problem's line |
| `line_id` | TEXT | Production line where the incident occurred |
| `description` | TEXT | Plain-language incident description |
| `customers` | TEXT | JSON array of customer_ids whose products are affected |
| `status` | TEXT | `open` / `in_progress` / `resolved` (CHECK) |
| `created_at` | TEXT | ISO 8601 timestamp |

**Status distribution:** 8 open · 5 in_progress · 7 resolved

**Sample rows:**

```
problem_id  product_name           line_id  status       created_at
PROB-001    Classic English Muffin LINE-1   open         2026-05-26T06:12:00
PROB-003    Flaxseed English Muffin LINE-1  in_progress  2026-05-25T14:00:00
PROB-005    Everything Bagel        LINE-2  resolved     2026-05-27T08:30:00
PROB-009    Garlic Naan Large       LINE-3  open         2026-05-28T06:00:00
PROB-020    Plain Croissant         LINE-7  open         2026-05-28T07:30:00
```

---

### 5.2 `line_status` — 7 rows

**Derived** from `problems` at seed time. One row per production line.

| Column | Type | Description |
|---|---|---|
| `line_id` | TEXT PK | `LINE-1` … `LINE-7` |
| `status` | TEXT | `safe` / `need_action` (CHECK) |

**Derivation rule:** if any problem for that line has `status != 'resolved'` → `need_action`, else `safe`.

**All rows:**

```
line_id  status
LINE-1   need_action   (3 active problems)
LINE-2   safe          (all problems resolved)
LINE-3   need_action   (2 active problems)
LINE-4   safe          (all problems resolved)
LINE-5   need_action   (2 active problems)
LINE-6   need_action   (3 active problems)
LINE-7   need_action   (3 active problems)
```

> **Note for future work:** In production, `line_status` should be a SQL VIEW or recomputed by the API on each request, not a static seed table. The current static approach is intentional for the demo.

---

## 6. Tables — UI Data (Line Detail Page)

### 6.1 `involved_people` — 100 rows

Powers **Line Detail — Involved People tab**. One row per user per problem.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `problem_id` | TEXT FK | → `problems.problem_id` |
| `name` | TEXT | From `users.name` |
| `role` | TEXT | From `users.role` |
| `station` | TEXT | From `users.location` |
| `priority` | TEXT | `high` / `mid` / `low` — derived from role |

**Priority mapping:**

| Priority | Roles |
|---|---|
| `high` | Line Supervisor, Shift Supervisor, QA Lead, QA Manager, Plant Manager |
| `low` | Maintenance Tech, Process Tech, IT Support, Data Analyst, HR Manager, Safety Inspector |
| `mid` | All other roles |

**Sample (PROB-001):**

```
id  problem_id  name            role               station            priority
1   PROB-001    Nina Torres     Line Supervisor    Zone 1 — Mixing    high
2   PROB-001    Ben Adeyemi     Quality Inspector  QA Station 1       mid
3   PROB-001    Grace Park      Maintenance Tech   LINE-1 Mechanical  low
4   PROB-001    Omar Sharif     Production Coord.  Control Room       mid
5   PROB-001    Lily Chen       QA Inspector       QA Station 1B      mid
```

---

### 6.2 `actions` — 74 rows

Powers **Line Detail — Action tab**. Production-floor responses to each problem.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `problem_id` | TEXT FK | → `problems.problem_id` |
| `name` | TEXT | Short action name |
| `work` | TEXT | Description of what the action involves |
| `quality` | TEXT | `good` / `semigood` / `bad` (CHECK) |

Every problem has exactly one `good`, at least one `semigood`, and one `bad` action (3–4 rows per problem).

**Sample (PROB-001 — crack defects, oven temp):**

```
id  problem_id  name                        quality   work
1   PROB-001    Recalibrate Oven Zone 3     good      Adjust Zone 3 to 218°C; validate with thermocouple probe.
2   PROB-001    Increase QC Sampling Rate   semigood  Double CV camera sampling on LINE-1 until defect rate < 5%.
3   PROB-001    Repack as B-Grade           semigood  Sort cracked units; repack as B-grade for Bulk Barn.
4   PROB-001    Halt and Deep-Inspect Line  bad       Stop LINE-1 for full oven inspection; QA sign-off required.
```

---

### 6.3 `notify_people` — 100 rows

Powers **Line Detail — Notify tab**. Same user-per-problem structure as `involved_people` but with `responsibility` instead of `priority`.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `problem_id` | TEXT FK | → `problems.problem_id` |
| `name` | TEXT | From `users.name` |
| `role` | TEXT | From `users.role` |
| `availability` | TEXT | Live value from `users.availability` |
| `responsibility` | TEXT | `oncall` / `primary` / `secondary` (CHECK) |

**Responsibility mapping:**

| Responsibility | Roles |
|---|---|
| `oncall` | Line Supervisor, Shift Supervisor, QA Lead, QA Manager, Plant Manager |
| `primary` | Quality Inspector, QA Inspector, Food Safety Officer, Production Coord., Shift Engineer, B-Grade Coordinator, Process Tech, Maintenance Tech |
| `secondary` | All other roles |

**Sample (PROB-001):**

```
id  problem_id  name            role               availability  responsibility
1   PROB-001    Nina Torres     Line Supervisor    online        oncall
2   PROB-001    Ben Adeyemi     Quality Inspector  online        primary
3   PROB-001    Grace Park      Maintenance Tech   offline       primary
4   PROB-001    Omar Sharif     Production Coord.  busy          primary
5   PROB-001    Lily Chen       QA Inspector       online        primary
```

---

## 7. Tables — UI Data (Distributor Detail Page)

### 7.1 `involved_customers` — 43 rows

Powers **Distributor Detail — Involved People tab**. One row per customer per problem, derived via problem → sku_id → products.customers chain.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `problem_id` | TEXT FK | → `problems.problem_id` |
| `name` | TEXT | Customer name |
| `deadline` | TEXT | ISO 8601 date — priority-tiered random within seed window |
| `station` | TEXT | From `customers.location` |
| `priority` | TEXT | From `customers.importance` (`high` / `mid` / `low`) |

**Deadline generation rule:**
- `high` importance → 2–7 days from 2026-05-28
- `mid` importance → 5–14 days
- `low` importance → 10–21 days

**Sample:**

```
id  problem_id  name           deadline    station         priority
1   PROB-001    Loblaws        2026-05-31  Brampton, ON    high
2   PROB-001    Metro          2026-06-04  Toronto, ON     high
3   PROB-001    Second Harvest 2026-06-09  Toronto, ON     low
```

---

### 7.2 `dist_actions` — 70 rows

Powers **Distributor Detail — Action tab**. Same structure as `actions` but contains distributor-facing responses (what customers/distributors should do) rather than production-line fixes.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `problem_id` | TEXT FK | → `problems.problem_id` |
| `name` | TEXT | Short action name |
| `work` | TEXT | Description of what the distributor should do |
| `quality` | TEXT | `good` / `semigood` / `bad` (CHECK) |

**Sample (PROB-001):**

```
id  problem_id  name                       quality   work
1   PROB-001    Adjust Delivery Window     good      Push delivery 3 days to allow defect rate to stabilise.
2   PROB-001    Accept B-Grade Substitution semigood Accept B-grade units at reduced price to maintain supply.
3   PROB-001    Notify Retail Partners     semigood  Alert downstream stores of potential short supply.
4   PROB-001    Hold Order and Escalate    bad       Freeze order; escalate to FGF account manager.
```

---

## 8. Entity Relationships

```
products ──────────────────────────────────────────────┐
   │                                                    │
   │ (sku_id)                                          │
   ├──► batches ──► qc_results                         │
   │        │                                          │
   │        └──► decision_log                          │
   │                                                    │
   ├──► customer_specs ◄── customers                   │
   │                           │                       │
   │                           └──► involved_customers │
   │                                                    │
   └──► problems ◄──────────────────────────────────────┘
            │
            ├──► actions          (Line Detail — Action Tab)
            ├──► dist_actions     (Distributor Detail — Action Tab)
            ├──► involved_people  (Line Detail — Involved People)
            ├──► notify_people    (Line Detail — Notify)
            └──► involved_customers (Distributor Detail — Involved People)

users ──────► involved_people  (id → users_involved JSON in problems)
users ──────► notify_people

line_status  (derived from problems.line_id + problems.status)
```

---

## 9. Database Summary

| Table | Rows | Type | Powers |
|---|---|---|---|
| `products` | 200 | Reference | Agent context, product lookup |
| `customers` | 6 | Reference | Agent SLA checks, distributor pages |
| `customer_specs` | 13 | Reference | Agent SLA threshold decisions |
| `users` | 50 | Reference | Involved People, Notify tabs, login |
| `batches` | 4 | Live | All agent monitoring |
| `qc_results` | 273 | Live (append) | Agent defect trend analysis |
| `decision_log` | 3 | Live (append) | Decision history, override tracking |
| `problems` | 20 | Incident | All incident-derived tables |
| `line_status` | 7 | Derived | Line portal status grid |
| `actions` | 74 | UI | Line Detail — Action Tab |
| `dist_actions` | 70 | UI | Distributor Detail — Action Tab |
| `involved_people` | 100 | UI | Line Detail — Involved People |
| `notify_people` | 100 | UI | Line Detail — Notify |
| `involved_customers` | 43 | UI | Distributor Detail — Involved People |
| **Total** | **957** | | |

---

## 10. Seed Script Architecture (`data/seed_db.py`)

The seed script is fully idempotent and self-contained.

### Drop order (reverse FK dependency)
```python
DROP decision_log → qc_results → customer_specs → batches
  → dist_actions → involved_customers → notify_people
  → actions → involved_people → line_status → problems
  → users → customers → products
```

### Seed order (satisfies FK dependencies)
```
products → customers → customer_specs → users → batches
→ qc_results → decision_log → problems
→ dist_actions → involved_customers → notify_people
→ actions → involved_people → line_status
```

### Key helpers defined in the script

```python
LINE_USERS = {
    "LINE-1": ["nina.torres", "ben.adeyemi", ...],
    ...
}

def users_for(lines) -> list[str]:
    # returns top 5 usernames across given lines

def ing(base_key, *extra_keys) -> str:
    # returns json.dumps() of combined ingredient list

DESC = { "muffin": "...", "bagel": "...", ... }
# 12 production description templates by category

def _priority(role) -> "high" | "mid" | "low"
def _responsibility(role) -> "oncall" | "primary" | "secondary"
```

### Reproducibility
`random.seed(42)` is set at the top of the script — every run produces identical data.

---

## 11. Technical Notes for Future Work

### 11.1 `line_status` should become a VIEW
Currently seeded statically. In production it should be:
```sql
CREATE VIEW line_status AS
SELECT line_id,
       CASE WHEN COUNT(*) > 0 THEN 'need_action' ELSE 'safe' END AS status
FROM problems
WHERE status != 'resolved'
GROUP BY line_id;
```
Or recomputed by the API on each `/lines` request.

### 11.2 `problems` is currently hand-seeded
In production, problems should be written by the agent chain when a batch breaches SLA. The Decision Agent should INSERT a new row into `problems` with the affected SKU, line, users, and customers when it recommends `escalate` or `warn`.

### 11.3 `involved_people`, `notify_people`, `actions`, `dist_actions` are pre-computed
These tables are currently generated at seed time. In production they should be generated dynamically when a problem is created — either via a trigger, or by the API when the problem is first fetched.

### 11.4 Missing tables (backlog)
The following tables are referenced in the backlog but not yet seeded:
- `draft_emails` — for Distributor Portal customer draft emails (F-T10/F-T11)
- `b_grade_demand` — input for agent tool `check_b_grade_demand`
- `inventory` — input for agent tool `get_raw_material_inventory`
- `recovery_proposals` — output table for Recovery Planner agent

### 11.5 JSON arrays in SQLite
All list fields (`ingredients`, `line`, `customers`, `users_involved`, `users`, `products`) are stored as `TEXT` containing JSON arrays. When reading:
```python
import json
lines = json.loads(row["line"])          # → ["LINE-1", "LINE-3"]
```
When writing:
```python
json.dumps(["LINE-1", "LINE-3"])         # → '["LINE-1", "LINE-3"]'
```
SQLite's `json_array_length()` and `json_each()` functions can query these inline:
```sql
SELECT sku_id FROM products WHERE json_array_length(line) > 1;
SELECT p.sku_id FROM products p, json_each(p.line) WHERE value = 'LINE-2';
```

### 11.6 FK enforcement
`PRAGMA foreign_keys = ON` is set at the start of every connection. The seed script temporarily sets `PRAGMA foreign_keys = OFF` during the DROP sequence, then re-enables it before any CREATE or INSERT.

### 11.7 Agent-readable columns
The 5-agent chain reads these columns most frequently:
- `batches.defect_qty / batches.produced_qty` — current defect rate
- `customer_specs.max_defect_pct` — SLA threshold
- `customer_specs.repack_approved` / `b_grade_approved` — allowed recovery paths
- `products.weight_target_g` / `weight_tolerance_g` — spec for size defects
- `decision_log` — prior decisions for context window

### 11.8 Indexes defined
```sql
idx_qc_batch_ts    ON qc_results(batch_id, timestamp)    -- agent trend queries
idx_qc_severity    ON qc_results(severity, timestamp)    -- food-safety escalation
idx_batch_status   ON batches(status)                    -- dashboard active-batch queries
idx_decision_batch ON decision_log(batch_id, created_at) -- decision history lookup
```
