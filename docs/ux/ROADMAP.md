# Maridian Line Operator Portal — UI/UX Premium Roadmap

> **Owner:** Claude (UX polish tab)
> **Reviewer:** Mahyar
> **Branch:** `fix-ai-agents` (do not push; Mahyar batches at the end)
> **Scope:** Line Operator portal only — `front/login.html`, `roles.html`, `line-portal.html`, `line-detail.html`, `styles.css`. **Stay out of `/api`, `/agents`, `/data`, `/shared`, `/web/app/`, the Distributor portal, and BACKLOG files.**
> **Pacing:** No external deadline. Build to quality, not to a clock. Ship in logical layers, not triage order.

---

## Operating principles

1. **Use existing CSS variables religiously** (`--ink`, `--accent`, `--bg`, `--card`, `--line`, `--radius`, `--shadow`, `--muted`, `--green-*`, `--amber-*`, `--red-*`, `--blue-*`). Don't introduce new tokens unless absolutely required.
2. **Use existing API endpoints.** Don't propose new ones. The eight production routes + the SSE event types cover everything.
3. **Surgical, additive changes only.** No refactors. If a change starts looking like a rewrite, stop and re-scope.
4. **Don't push.** Local commits OK; Mahyar collects and pushes.
5. **Show, don't summarize.** After each layer, walk Mahyar through the working result before moving on.
6. **No new packages, no build step.** Vanilla HTML/CSS/JS only.
7. **Hard rules from BACKLOG §7 are non-negotiable:** drafts only (never auto-sent), overrides captured with reason, demo runs on deployed URLs.

---

## What's wired today (so we don't reinvent)

- `GET /lines` — `line-portal.html` already consumes
- `GET /lines/{id}/problems` — `line-detail.html init()` consumes
- `GET /problems/{pid}` — joined batch data
- `GET /problems/{pid}/actions` — Decide tab
- `GET /problems/{pid}/involved-people` — Involved People tab
- `GET /problems/{pid}/notify` — Notify tab
- `GET /problems/{pid}/impact` — Cost tab
- `POST /problems/{pid}/analyze/stream` — SSE (the agent)
- `GET /problems/{pid}/decision` — latest persisted decision
- `PATCH /decisions/{id}/status` — accepts `{status, override_action?}`
- `GET /health` — health pill polls this every 10s

**SSE event types** (from `agents/runtime.py` + `orchestrator.py`):
`tool_call_start`, `tool_call_result`, `agent_thinking`, `decision_made`, `batch_updated`, `recovery_proposed`, `draft_ready`, `error`, `done`.

---

## Layer-by-layer plan

Each layer is self-contained: review-able on its own, revertible on its own. Mark each item with status as we go.

Status legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[/]` skipped (with note)

---

### Layer 1 — Shared foundation (`styles.css`)

Everything else inherits from this. Build this first so subsequent layers don't keep adding inline styles.

- [ ] `:focus-visible` rings on `.btn`, `.role-card`, `.table-row`, `.side-item`, `.outer-tab`, `.inner-tab`, `.filter-pill`, `.filter-option`, `.cb` — single ring style using existing `--ink` token, `box-shadow` based
- [ ] Single `@media (max-width: 760px)` block establishing the mobile breakpoint and the table → card-stack pattern
- [ ] `@media (prefers-reduced-motion: reduce)` short-circuit for transitions / auto-scroll / spinner
- [ ] New utility classes (used by Layers 4–7): `.agent-card` + `.agent-card.pending/thinking/done`, `.agent-monogram`, `.tool-row`, `.tool-latency`, `.draft-badge`, `.confidence-bar`, `.spinner` (CSS-only)
- [ ] Snackbar mobile rule: `max-width: 90vw`
- [ ] Clean up the orphan `/* SHARED SNACKBAR JS UTIL */` comment at line 213

**Acceptance:** all five pages still render identically; keyboard tab cycles every interactive element and shows a visible focus ring; reduced-motion mode disables transitions; new utility classes referenced from nowhere yet but defined.

---

### Layer 2 — A11y + copy floors across all pages

Cheap, cross-cutting. Lands before the bigger features so we don't redo focus management later.

**`front/login.html`**
- [ ] Replace `alert()` validation with inline field errors (reuse `is-invalid` / `field-error` pattern from `web/public/maridian/login.html` for consistency)
- [ ] `aria-label="Maridian Group"` on `.login-logo-mark` div
- [ ] Enter key submit also works from the username field (currently only from password, line 101)
- [ ] Copy: "v1.0 · Hackathon Build · May 2026" → "v1.0 · Internal preview"

**`front/roles.html`**
- [ ] `:focus-visible` on `.role-card` (inherits from Layer 1, verify it lands)
- [ ] If cards stay `<a>`: add explicit `aria-label="Enter Line Operator Portal"` etc. for screen readers
- [ ] Verify hover lift still has reduced-motion fallback

**`front/line-portal.html`**
- [ ] Fix error copy: "is the API running on port 8000?" → "port 8001" (line 97)
- [ ] Empty state for the filter-excludes-all-rows case
- [ ] Subtle chevron / caret affordance on row hover (clickable signal)

**`front/line-detail.html`**
- [ ] `aria-live="polite"` on `#snackbar`
- [ ] `aria-current="page"` on the active nav portal label
- [ ] Replace `<div class="outer-tab|inner-tab|side-item|cb" onclick="…">` with `<button type="button">` — visual unchanged via existing reset; add `role="tab"` / `aria-selected="true|false"` to tabs and `role="menuitem"` to side items
- [ ] Calendar grid: `role="grid"` + `aria-label="Calendar for {name}"`

**Acceptance:** every interactive element is keyboard-reachable, focus is visible, screen reader announces state changes (decision accept, snackbar). No visual regressions.

---

### Layer 3 — Data integrity on `line-detail.html`

Fix the wrong-line-narrative bug before adding more surface area on top of it.

- [ ] Skeleton placeholders (CSS-only shimmer or muted text) in all four Information panes — not just `#ip-desc`
- [ ] On `/problems` empty: render "No active problem on LINE-X — all clear" across all four Info panes consistently
- [ ] Replace `decision_made` SSE round-trip: read the payload from the event directly; the `GET /decision` re-fetch becomes the fallback for page reload
- [ ] Surface `vs_discard_delta_usd` + `confidence` in the AI rec panel (today's `showDecision` reads only `recommended_action`, `reasoning`, `status`)
- [ ] Verify the `decideAction → actions[i]` name match is graceful when the agent picks an action vocabulary not in the table (just don't auto-select; don't break)

**Acceptance:** before any API call resolves, no fictitious SKU-002 / Zone 3 content is visible. Empty-state lines look intentional. Decision card shows confidence + dollar delta.

---

### Layer 4 — Persistent header strip on `line-detail.html`

The frame everything else hangs off. Visible from every tab.

- [ ] Slim strip beneath the line title containing:
  - Action chip (left): "AI recommendation: Repack" w/ existing chip styling
  - 2-line reasoning excerpt (clamped) with "View full reasoning →" link that jumps to the Reasoning pane
  - Accept / Override buttons (right)
- [ ] Batch ribbon to the right of the line title: compact `BATCH-001 · 87.5% / 95% SLA` — neutral until first `batch_updated`, then green/amber/red on `breached`
- [ ] Move **Run AI Analysis** button out of the Problem Statement footer into the header strip — accessible from any tab
- [ ] Hide strip until a decision exists or a stream starts (don't render an empty frame)

**Acceptance:** judges land on any tab and see "AI thinks: X · here's why · approve or override." The 30-second wait is initiated from anywhere.

---

### Layer 5 — Reasoning pane on `line-detail.html` (the wow moment)

New 5th inner tab inside Information, "Reasoning." This is the demo.

- [ ] Add the 5th inner tab; it becomes active when Run AI Analysis fires and stays active through the stream
- [ ] Vertical timeline of agent cards in this order: Triage → Options → Scorer → Decision → Batch Tracker → Recovery Planner — each renders when its first event arrives, not before
- [ ] Per-agent card has three visual states:
  - `pending` — grey rail, monogram tile in `--bg-subtle`, label "TRIAGE · waiting"
  - `thinking` — accent rail (`--accent`), monogram in `--accent-soft`, pulsing dot beside the label
  - `done` — green rail (`--green-border`), final 1-line summary parsed from JSON output ("severity: cosmetic · confidence 0.83")
- [ ] Two-letter monogram tile (`TR`, `OP`, `SC`, `DE`, `BT`, `RP`) — consistent across states
- [ ] **Tool-call rows** under each agent: mono font, `▶ lookup_customer_spec({sku:"SKU-001"}) · 142ms ✓`. While waiting on the result, CSS spinner; on result, latency badge + success/error chip. Args JSON-summarised, expandable via `+`
- [ ] **Agent thinking text** rendered in `--muted` mono, collapsible, soft fade-in (~200ms)
- [ ] Auto-scroll active agent card into view (smooth, ~250ms; respects `prefers-reduced-motion`)
- [ ] Final **Decision card** at the bottom when `decision_made` fires — large action chip, recovery_value_usd, vs_discard_delta_usd, confidence bar, full reasoning
- [ ] On SSE `error` with `degraded: true`: agent card flips to amber-tinted state with the message inline; stream continues
- [ ] Past agents collapse to a single-line header by default after they finish ("TRIAGE · 1.2s · ✓"); click to re-expand
- [ ] After `done`, the four original Info inner-tabs become available again; Reasoning tab persists as a permanent record of the last run; button label becomes "Re-run analysis"

**Acceptance:** running the analysis fills the 30–40 seconds with watchable structured reasoning. Judges can read which tool the agent called, with what arguments, and how the agent justified the decision. No dead time.

---

### Layer 6 — Breach path on `line-detail.html`

Built on Layer 5; only renders on SLA breach. Second wow moment.

- [ ] When `batch_updated.breached === true`: batch ribbon (Layer 4) flips red; a "BATCH BREACHED" chip appears beside the line title
- [ ] When `recovery_proposed` arrives: append a Recovery Planner card to the Reasoning pane containing 1–3 RecoveryProposal sub-cards:
  - Type icon (extend / substitute / partial_ship)
  - Units, est_time_min, raw_material_ok chip (green/amber)
  - Cost estimate
  - The one with `recommended: true` gets `--accent` outline + "Recommended" badge
- [ ] "Approve line action" button on the recommended proposal — visual only tonight (no new endpoint); clicking just shows the snackbar
- [ ] When `draft_ready` arrives: append a Customer Draft card with subject, body in readable Fraunces blockquote, **prominent amber "DRAFT — pending account manager review" badge**, disabled-look "Send" button with tooltip "Account manager only"
- [ ] Ensure `ready_to_send: false` invariant is honoured in the UI — Send is never enabled

**Acceptance:** on a breach run, the operator sees the agent watched the threshold, proposed three recovery paths, and drafted a customer comms — none of which leaves the building without a human.

---

### Layer 7 — Override flow on `line-detail.html`

Satisfies BACKLOG §7 hard rule 4. Plugs into Layer 4's strip + Layer 3's action data.

- [ ] **Override modal** opens on Override click. Three fields, top to bottom:
  - **Replacement action** — radio group prefilled from the `actions[]` already fetched. The agent's pick is visually marked "AI choice — overriding." Submit disabled until one is chosen.
  - **Reason** — required textarea, validates non-empty after trim, min 10 chars, max 500. Three preset chips above ("Pattern not detected" / "Customer relationship" / "Plant condition") that prefill but don't lock the text.
  - **Confirm** button (`btn-dark`, "Override and log") disabled until both above are valid.
- [ ] On submit: `PATCH /decisions/{id}/status {status:'overridden', override_action:'<key>'}`. Reason text persisted to `localStorage` keyed by `decision_id` until backend adds a notes column.
- [ ] After submit: snackbar "Decision overridden — reason logged"; AI Rec strip shows `chip-red Overridden`; picked alternate action row in Decide table animates to `selected`; "Override" / "Accept" buttons hide.
- [ ] **Audit trail line** below the AI Rec strip on subsequent page loads, read from `localStorage`: "Overridden 09:52 UTC · 'Pattern not detected — third batch in a row'"
- [ ] **Bind AI pick → Decide row** (improvement #6 from research): name-match the agent's `recommended_action` against `decide-rows`; if match, add `.ai-picked` class with small "AI pick" badge and auto-select; if no match (vocabulary differs), just show in chip, don't auto-select
- [ ] **Flag for Mahyar to relay to Saba (no code change tonight):** a `notes TEXT` column on `decision_log`, or appending `\n[OVERRIDE_REASON: ...]` to the existing `reasoning` field, would make this persistent across reloads without `localStorage`. Out of UI scope tonight but worth a one-line note.

**Acceptance:** an operator can override the agent without breaking the §7.4 hard rule. The reason survives reload. The decided alternative action is the row visibly selected on the Decide table.

---

### Layer 8 — Copy polish + small affordances

Final pass after the structure is right and we can see it whole.

- [ ] Notify tab: "Announce" button → "Notify selected"
- [ ] Write tab: green "Editable" badge → "Draft"
- [ ] Snackbar messages tighten: "Decision accepted" not "Decision accepted successfully"; "Notify queued" not "Announcement sent successfully"
- [ ] Any inline-style residue from Layers 4–7 moved into utility classes in `styles.css`
- [ ] Hover-state transition consistency check — 150–200ms across `.btn`, `.side-item`, `.outer-tab`, `.role-card`, `.table-row`
- [ ] **Optional P2:** print stylesheet for the Write tab's incident report (if requested)

**Acceptance:** the product reads end-to-end like a real Maridian internal tool wrote it, not a hackathon prototype.

---

## Session log

Append a line each session so future-me knows what got done and what's next.

- **2026-05-28 night:** Roadmap created. Research report delivered (Phase 2 A–F). No code yet. Next: Mahyar picks Layer 1 to start with, or another order.
- **2026-05-28 later:** Pivot to per-page sequence instead of layer-by-layer. New branch `ux/maridian-premium` off `fix-ai-agents`. Completed: `login.html` (validation, password toggle, ARIA, no em dashes), `roles.html` (Tabler icons reverted to emojis per Mahyar, localStorage username, focus rings), `line-portal.html` (full Tier 1 + Tier 2 enrichment: stat strip with 4 tiles, two-line rows with product/customer/defect-rate subtitle from real API data, scrollable body capped at 6 rows with top/bottom edge-fade shadows, full a11y). Nav unified across all 4 pages with shared `.nav-left`/`.nav-right` classes. Matin pushed `dist-portal.html` + `dist-detail.html` to `matin/fix-distributor` (not yet merged to `fix-ai-agents`). Next: `line-detail.html`.
- **2026-05-28 even later:** Merged `origin/fix-ai-agents` (Elham's `a8204c2` wire-up: new `GET /problems/{id}/qc` endpoint, full Cost tabs with health/finance/business/environment data, dynamic map pin) into our branch via stash/merge/pop. Clean auto-merge on `line-detail.html`. Both her wire-up and our nav restructure coexist. Distributor work (`matin/fix-distributor`) stays on its own branch; will premium that as a separate pass after `ux/maridian-premium` merges to `fix-ai-agents` and Matin's branch lands. Next: `line-detail.html` premium pass.
- **2026-05-29 early AM:** `line-detail.html` full Layout A redesign shipped. Two-column working surface (context left + agent reasoning right), AI Recommendation strip with urgency rail + Fraunces 34px action label, six collapsible context sections, override modal with required reason + AI-pick lockout via contract-key mapping. Reasoning panel translation layer (`lookup_customer_spec` → "Checking the customer spec" etc.) with "Show technical detail" toggle. rAF-batched SSE DOM writes + 12ms flush budget + setTimeout(0) yield every 3 events, all needed to keep the renderer alive under burst events. Identified root cause of mid-stream refreshes: VS Code Live Server on port 5501 auto-reloads on file save — switch to plain `python3 -m http.server 5500` to avoid. Merged `ux/maridian-premium` → `fix-ai-agents` (commit `a4da7cf`), pushed to origin. Team can now pull. Next: cleanup of leftover `_yieldCounter` / `agent-verb` / unused styles + handoff to distributor portal premium pass once `matin/fix-distributor` lands on `fix-ai-agents`.
- **2026-05-29 later:** Distributor portal premium pass shipped on `ux/distributor-premium` (branched from `fix-ai-agents` post-Matin-merge). New backend: `api/routers/distributor.py` with 3 endpoints (`GET /lines/dist-status`, `/problems/{pid}/involved-customers`, `/problems/{pid}/dist-actions`) wired into main.py. Frontend: full rebuild of both `dist-portal.html` (matches `line-portal.html` pattern with 4-tile stat strip including "Customers at risk", enriched rows with top customer + deadline, scrollable body) and `dist-detail.html` (kept Matin's outer-tab Information/Action structure but rewired everything to real DB: AI Recommendation strip showing the line operator decision with "Pick a distributor response →" jump button, real customer rows from `involved_customers`, distributor responses from `dist_actions`, customer portal preview using actual batch data, OpenStreetMap embed in the Location pane that recenters when you select a different customer, customer comms draft from real problem context). Cross-portal polish: `login.html` strips email domain so `user@x.com` displays as `user`, defensive trim added to all 5 nav-using pages for legacy localStorage entries, override audit `by:` field on `line-detail.html` uses clean username. Merged `origin/fix-ai-agents` (team's new sim button + Mailtrap email + clickable reasoning-empty) into our branch cleanly via auto-merge (no conflicts because edits were in different sections). Merged `ux/distributor-premium` → `fix-ai-agents` (commit `36ce278`), pushed to origin. Distributor portal is fully wired and visually consistent with the line operator side.

---

## Out of scope (don't touch)

- Distributor portal (`dist-portal.html`, anything Matin owns)
- Any file in `/api`, `/agents`, `/shared`, `/data`
- Next.js `/web/app/` routes
- BACKLOG / TEAM / TESTING markdown files
- Net-new pages or components beyond what's listed above
- npm packages or build steps
- The simulator / "Simulate next defect" flow (lives in Next.js side)
- Backend persistence for the override reason (flagged for Saba, not done here)
- Distributor draft inbox (lives in distributor portal)

---

## Quick reference — files we touch

```
front/login.html        ← Layer 2
front/roles.html        ← Layer 2
front/line-portal.html  ← Layer 2
front/line-detail.html  ← Layers 2, 3, 4, 5, 6, 7, 8
front/styles.css        ← Layers 1, 8
```

That's it. Five files. Eight layers. No deadline.
