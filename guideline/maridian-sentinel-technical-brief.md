# Maridian Group — Sentinel Project: Technical Context Brief
## Purpose of This Document

This document is a complete technical and product context brief for the **Maridian Group Sentinel** project. It is intended to be used as a prompt context for AI-assisted development sessions. Any engineer on the team — backend, data engineering, AI engineering, or frontend — can feed this document to their Claude instance to get full project context before starting work.

---

## 1. What Is This Project?

**Maridian Group Sentinel** is an agentic AI decision-support system for a food manufacturing production line. A camera detects physical defects in baked products (e.g. cracked muffins, burned naan, missing toppings). The system runs detected defects through an AI reasoning chain and recommends a corrective action — with a dollar recovery value and confidence score attached. Human operators monitor decisions in real time and can accept or override them.

The system also handles batch fulfillment tracking, SLA monitoring, recovery proposals, customer draft emails, and escalation workflows.

**Hackathon submission date:** May 28, 2026
**Active branch:** `bahar-matin/E5-ui`

---

## 2. System Architecture Overview

```
Camera Feed
    │
    ▼
Defect Detection (CV Model)
    │
    ▼
AI Reasoning Chain (5 Claude agents in sequence)
    ├── Triage Agent        → classifies defect severity
    ├── Options Agent       → generates action options
    ├── Scorer Agent        → scores each option (cost, risk, quality)
    ├── Decision Agent      → selects best action + confidence score
    └── Recovery Agent      → drafts recovery proposal if SLA breach detected
    │
    ▼
Decision Output
    ├── Action: accept / route_b_grade / repack / escalate / scrap / warn / extend_run
    ├── Confidence score (0–100%)
    ├── Dollar recovery value vs discard baseline
    └── Reasoning text (streamed to UI)
    │
    ▼
Human Operator Review (Line Operator Portal)
    ├── Accept → logged, batch updated
    └── Override → reason required, logged
```

---

## 3. Data Models

### 3.1 Defect Event
```json
{
  "event_id": "evt_0042_ab3c4d",
  "line_id": "LINE-2",
  "defect_class": "burn_mark",
  "severity": 0.82,
  "timestamp": "2026-05-27T09:14:33Z",
  "sku_id": "SKU-002",
  "batch_id": "BATCH-003"
}
```

**Defect classes:**
| Class | Emoji | Label |
|---|---|---|
| crack | 🧁 | Crack |
| burn_mark | 🫓 | Burn mark |
| shape_variance | 🍪 | Shape variance |
| size_out_of_spec | 🍩 | Size out of spec |
| contamination | 🍞 | Contamination |
| missing_topping | 🥯 | Missing topping |
| underbaked | 🥖 | Underbaked |

---

### 3.2 Decision Output
```json
{
  "event_id": "evt_0042_ab3c4d",
  "action": "scrap",
  "confidence": 0.89,
  "recovery_value_usd": 47.50,
  "recovery_vs_discard_usd": 12.80,
  "reasoning": "Contamination detected exceeds threshold. Cannot reroute to B-grade.",
  "agent_chain": ["triage", "options", "scorer", "decision"],
  "escalated": false
}
```

**Decision actions and UI chip colors:**
| Action | Color | Label |
|---|---|---|
| continue | Green | Continue |
| route_b_grade | Green | Route to B-grade |
| warn | Blue | Warn |
| extend_run | Blue | Extend run |
| repack | Amber | Repack |
| escalate | Amber | Escalate |
| scrap | Red | Scrap |

---

### 3.3 Batch
```json
{
  "batch_id": "BATCH-003",
  "customer": "Metro",
  "sku": "SKU-002",
  "line_id": "LINE-2",
  "produced_prime": 850,
  "produced_b_grade": 9,
  "discarded": 141,
  "target_units": 1000,
  "fulfillment_pct": 85.0,
  "sla_threshold": 95.0,
  "breached": true
}
```

---

### 3.4 Recovery Proposal
```json
{
  "batch_id": "BATCH-001",
  "customer": "Loblaws",
  "options": [
    {
      "type": "extend",
      "units": 150,
      "estimated_time_min": 45,
      "raw_material_ok": true,
      "cost_estimate_usd": 320.00,
      "recommended": true,
      "rationale": "Raw materials available for 45-min extension..."
    }
  ],
  "draft_email": {
    "subject": "SKU-001 Blueberry Muffin — Production Status Update",
    "body": "Dear Loblaws team...",
    "tone": "matter_of_fact",
    "ready_to_send": false
  }
}
```

> ⚠️ **Critical rule:** `ready_to_send` is **always `false`**. Emails are never auto-sent. They are queued for human (account manager) review only.

---

### 3.5 Override Log
```json
{
  "event_id": "evt_0042_ab3c4d",
  "original_action": "scrap",
  "override_reason": "customer_special_handling",
  "override_notes": "",
  "operator_id": "sarah.mitchell",
  "timestamp": "2026-05-27T09:52:11Z"
}
```

---

## 4. Reference Data

### Customers
Loblaws, Costco, Metro, Sobeys, Walmart Canada, T&T Supermarket

### SKUs
| ID | Product |
|---|---|
| SKU-001 | Blueberry Muffin |
| SKU-002 | Everything Bagel |
| SKU-003 | Garlic Naan |
| SKU-004 | Chocolate Chip Cookie |
| SKU-005 | Glazed Donut |
| SKU-006 | Sourdough Loaf |

### Production Lines
LINE-1, LINE-2, LINE-3 (and up to LINE-7 in UI)

---

## 5. Design System (UI Tokens — DO NOT CHANGE)

These tokens are extracted directly from `tailwind.config.ts` and `globals.css`. All UI must use these exact values.

### Colors
| Token | Hex | Use |
|---|---|---|
| `bg` | `#f5f5f3` | Page background |
| `bg-subtle` | `#ebeae4` | Hover, secondary bg |
| `card` | `#ffffff` | Card/panel backgrounds |
| `ink` | `#1a1a18` | Primary text, dark buttons |
| `muted` | `#5f5e5a` | Secondary text |
| `muted-soft` | `#888780` | Tertiary text |
| `muted-softer` | `#b4b2a9` | Disabled, faint borders |
| `line` | `rgba(0,0,0,0.08)` | Default borders |
| `line-strong` | `rgba(0,0,0,0.16)` | Stronger borders |
| `accent` | `#8b3a1a` | Brand — rust/terracotta |
| `accent-soft` | `#f3e7df` | Accent backgrounds |

### Status Colors
| Semantic | BG | Text | Border |
|---|---|---|---|
| Green (safe/accepted) | `#eaf3de` | `#27500a` | `#97c459` |
| Amber (warning/repack) | `#faeeda` | `#633806` | `#ef9f27` |
| Red (critical/scrap) | `#fcebeb` | `#a32d2d` | `#f09595` |
| Blue (info/extend) | `#e6f1fb` | `#0c447c` | `#85b7eb` |

### Typography
| Role | Font | Weight | Size |
|---|---|---|---|
| Display / headlines | Fraunces (serif, variable) | 300–400 | 24–48px |
| Body / descriptions | Geist Sans | 400–500 | 13–15px |
| Labels / chips / IDs | Geist Mono | 400–500 | 10–13px |

### Shape & Spacing
- Border radius: **4px** on everything, **6px** on modals only
- Card padding: **24px**
- Button height: **32–36px**
- Max page width: **768px** (demo), **1024px** (dashboard)

---

## 6. Frontend — Pages & Navigation

The frontend is built as **4 separate HTML files** sharing one `styles.css`:

```
login.html          → sign in form (username + password)
roles.html          → portal selection (Line Operator or Distributor)
line-portal.html    → production lines table with status filter
line-detail.html    → line detail with tabs, side menu, all content sections
```

Navigation flow:
```
login.html → roles.html → line-portal.html → line-detail.html?line=LINE-X
```

The Distributor Portal mirrors the same structure and will be built as:
```
dist-portal.html    → distribution lines table
dist-detail.html    → detail with customer-specific views
```

### Line Detail Page Structure
```
Outer Tab: Information
  Side Menu:
    ├── Problem Statement
    │     Inner Tabs: Problem Description | Involved Products | Technical Line Details | Involved Capacity
    ├── Location
    │     Address field + Google Maps embed
    ├── Involved People
    │     Scrollable table (Name, Role, Station, Priority)
    │     Calendar web view (loads on row click)
    └── Cost
          Inner Tabs: Health | Finance | Business | Environment

Outer Tab: Action
  Side Menu:
    ├── Decide
    │     Scrollable table (Action Name, Action Work, Action Quality, Checkbox)
    │     Detail text field (updates on row click)
    │     Submit button → snackbar confirmation
    ├── Notify
    │     Scrollable table (Name, Role, Availability, Responsibility, Checkbox)
    │     Announce button → snackbar confirmation
    └── Write
          Editable incident report text area (pre-filled default)
          Done button → snackbar confirmation
```

### Distributor Portal Differences
- Nav subtitle: "Distributor Portal"
- Back link: "← Back to Distribution Lines"
- Eyebrow: "DISTRIBUTION STATUS"
- Involved People → **Involved Customer** (columns: Name, Deadline, Station, Priority)
- Calendar web view → **Customer web portal embed** (loads customer's order portal URL on row click)
- Notify columns: Name, Role, **Contact Option**, Priority

---

## 7. Role Responsibilities

---

### 7.1 Backend Engineer

**Your job:** Build and expose the REST API that powers all data flowing into the UI.

**Key endpoints to implement:**

```
GET  /api/lines                          → list of lines with current status
GET  /api/lines/:line_id                 → line detail (defects, batch, people)
GET  /api/lines/:line_id/defects         → recent defect events for a line
GET  /api/batches/:batch_id              → batch fulfillment data
POST /api/decisions/:event_id/accept     → operator accepts AI decision
POST /api/decisions/:event_id/override   → operator overrides (requires reason)
GET  /api/recovery/:batch_id             → recovery proposal for breached batch
POST /api/announcements                  → send announcement to selected people
POST /api/reports                        → save written incident report
GET  /api/dashboard                      → aggregate analytics (decisions, recovery, overrides)
GET  /api/drafts                         → draft customer emails queue
POST /api/drafts/:id/mark-sent           → mark draft as reviewed (does NOT send email)
```

**Data contracts:** Use the JSON schemas in Section 3 above exactly. The frontend reads these fields by name.

**Critical rules:**
- `ready_to_send` on draft emails must **always be `false`** — never allow auto-send
- Override endpoint must **require** a reason field — reject requests without it
- All decisions must be logged with operator ID and timestamp

**Stack hints:** The existing codebase uses TypeScript. Suggest Express or Fastify with a PostgreSQL database. Use Prisma for ORM.

---

### 7.2 Data Engineer

**Your job:** Own the data pipeline from raw production events to the structured data the AI agents and backend consume.

**Pipeline stages:**

```
1. Ingest
   Camera feed → defect detection model → raw defect event stream
   Source: MQTT or Kafka topic `production.defects.raw`

2. Transform
   Enrich raw events with:
   - SKU metadata (from product catalog)
   - Line metadata (current batch, shift, operator on duty)
   - Historical defect rate for this line/SKU combination
   Output topic: `production.defects.enriched`

3. Batch Aggregation
   Continuously update batch fulfillment metrics:
   - produced_prime, produced_b_grade, discarded counts
   - fulfillment_pct = produced_prime / target_units × 100
   - SLA breach detection (fulfillment_pct < sla_threshold)
   Store in: `batches` table, updated on every decision event

4. Analytics Aggregation
   Nightly or on-demand roll-up:
   - Total decisions by action type
   - Recovery value captured vs baseline discard
   - Override rate
   - Confidence score distribution
   Store in: `analytics_snapshots` table
```

**Key tables to own:**
- `defect_events` — raw and enriched defect records
- `batches` — live batch fulfillment state
- `decisions` — AI and operator decision log
- `overrides` — override log with reasons
- `analytics_snapshots` — aggregated metrics

**Data quality rules:**
- Flag any event where `severity` is missing or null — do not pass to AI chain
- Reject batch records where `target_units` is 0 or negative
- Ensure `fulfillment_pct` is always recomputed server-side — never trust a client-supplied value

**Reference data to seed:**
- Customers: Loblaws, Costco, Metro, Sobeys, Walmart Canada, T&T Supermarket
- SKUs: SKU-001 through SKU-006 (see Section 4)
- Lines: LINE-1 through LINE-7
- SLA thresholds: default 95% unless customer contract overrides

---

### 7.3 AI Engineer

**Your job:** Build and maintain the 5-agent reasoning chain that processes each defect event and produces a decision.

**Agent Chain (sequential):**

```
Agent 1: Triage Agent
  Input:  enriched defect event (class, severity, sku, line, batch context)
  Output: severity classification (critical / high / medium / low), recommended escalation flag
  Prompt focus: food safety thresholds, regulatory limits, historical defect patterns

Agent 2: Options Agent
  Input:  triage output + batch context (current fulfillment, SLA status)
  Output: list of 2–4 candidate actions with brief rationale for each
  Actions: continue, route_b_grade, repack, escalate, scrap, warn, extend_run

Agent 3: Scorer Agent
  Input:  options list + cost model (unit value, B-grade value, labour cost, SLA penalty)
  Output: scored options with dollar recovery value vs discard baseline and confidence score per option

Agent 4: Decision Agent
  Input:  scored options
  Output: selected action, final confidence score (0–100%), reasoning text (2–3 sentences)
  Rule: if any option triggers escalate, set escalated=true and disable Accept button in UI

Agent 5: Recovery Agent (only triggered when SLA breach detected)
  Input:  batch state + customer SLA data + raw material inventory
  Output: recovery proposal with 1–3 options (extend / substitute / partial_ship)
           + draft customer status email (tone: matter_of_fact, ready_to_send: ALWAYS false)
```

**Model:** Use `claude-sonnet-4-20250514` for all agents. Set `max_tokens: 1000` per agent call.

**Streaming:** The Reasoning Stream component in the UI reads the agent chain output as a live log. Each log row has a type prefix:
- `…` thinking
- `→` tool start
- `←` tool result
- `✓` decision
- `◆` batch update
- `⚡` recovery
- `✉` draft email
- `!` error
- `●` done

Emit these log events via WebSocket or SSE to the frontend as the chain runs.

**Tool use:** Agents may call these tools:
- `get_batch_status(batch_id)` → current fulfillment, SLA status
- `get_historical_defect_rate(line_id, sku_id, days)` → defect frequency context
- `get_raw_material_inventory(sku_id)` → for Recovery Agent
- `get_cost_model(sku_id)` → unit costs, B-grade value, labour rates

**Confidence calibration:** The Decision Agent's confidence score must reflect actual uncertainty. Do not default to high confidence. A contamination defect with borderline severity should output 60–70%, not 95%.

**Output schema:** All agent outputs must match the decision JSON schema in Section 3.2 exactly. The backend validates against this schema before storing.

---

### 7.4 Frontend / HR Engineer

> Note: This role covers the frontend integration layer and human-facing workflow configuration. "HR" in this context refers to Human Review — configuring which decisions require mandatory human review vs. can be auto-logged.

**Your job:** Connect the HTML/CSS frontend to live backend APIs, implement real-time streaming, and configure the human review rules.

**Frontend integration tasks:**

1. **Replace static data with API calls**
   - `line-portal.html` → fetch `/api/lines` on load, re-render table
   - `line-detail.html` → fetch `/api/lines/:line_id` on load, populate all sections
   - Pass `?line=LINE-X` URL param to all API calls

2. **Wire up action buttons**
   - Accept button → `POST /api/decisions/:event_id/accept`
   - Override button → open override modal → `POST /api/decisions/:event_id/override`
   - Announce button (Notify section) → `POST /api/announcements`
   - Done button (Write section) → `POST /api/reports`
   - Mark as sent (Draft Queue) → `POST /api/drafts/:id/mark-sent`

3. **Implement real-time Reasoning Stream**
   - Connect to WebSocket or SSE endpoint from AI engineer
   - Render each log event as a row in the Reasoning Stream component
   - Color rows by type prefix (see AI Engineer section above)
   - Auto-scroll to bottom as new rows arrive

4. **Google Maps embed**
   - Replace the placeholder map in the Location section with a real Google Maps embed
   - Use the facility address from the API response
   - Center pin on coordinates returned by backend

5. **Human Review configuration (HR rules)**
   Configure which decision types require mandatory human review before being logged:
   ```
   Always require human review:
     - action = "escalate"
     - action = "scrap" AND severity > 0.9
     - confidence < 0.65

   Auto-log without review (low-risk fast path):
     - action = "continue" AND confidence > 0.85
     - action = "route_b_grade" AND confidence > 0.80
   ```
   These rules must be configurable — store them in a `review_rules` table, not hardcoded.

6. **Distributor Portal**
   Build `dist-portal.html` and `dist-detail.html` following the same structure as the Line Operator pages. Key differences:
   - Involved People tab → Involved Customer (columns: Name, Deadline, Station, Priority)
   - Calendar embed → Customer web portal embed (URL per customer from backend)
   - Notify columns: Name, Role, Contact Option, Priority
   - Back link: "← Back to Distribution Lines"
   - Eyebrow: "DISTRIBUTION STATUS"

---

## 8. Integration Points Between Roles

| From | To | What |
|---|---|---|
| Data Engineer | Backend | Enriched defect events via `production.defects.enriched` Kafka topic |
| Data Engineer | AI Engineer | Batch context, historical rates via shared DB tables |
| AI Engineer | Backend | Decision output via `POST /internal/decisions` after chain completes |
| AI Engineer | Frontend | Real-time reasoning stream via WebSocket/SSE |
| Backend | Frontend | All REST API endpoints (Section 7.1) |
| Backend | Data Engineer | Decision + override events written back to `decisions` table |

---

## 9. Environment & Repo Notes

- **Branch:** `bahar-matin/E5-ui`
- **Frontend:** Pure HTML/CSS/JS, no framework. 4 files + 1 shared CSS. Located in `/frontend/`
- **Design tokens:** `tailwind.config.ts` and `globals.css` — do not change these
- **Backend:** TypeScript, suggest Express/Fastify + PostgreSQL + Prisma
- **AI chain:** Claude API, model `claude-sonnet-4-20250514`
- **Streaming:** WebSocket or SSE — AI engineer chooses, frontend engineer consumes

---

## 10. What "Done" Looks Like

The project is complete when:

1. A simulated defect event on LINE-2 flows through the full 5-agent chain
2. The decision streams live into the Line Operator Portal Reasoning Stream
3. An operator can Accept or Override the decision from the UI
4. The batch fulfillment tracker updates in real time
5. An SLA breach triggers a Recovery Proposal modal
6. The drafted customer email appears in the Draft Queue (never auto-sent)
7. The Distributor Portal shows order status and customer portal embeds
8. All analytics metrics (Section 7.3 of this doc, Dashboard page) reflect real data
9. Override decisions require and log a reason
10. Human review rules gate escalation and low-confidence decisions

---

*Document generated: May 28, 2026 — Maridian Group Sentinel, branch bahar-matin/E5-ui*
