# Demo Roadmap — Fri 10:50 → 1:00 PM

Working backward from "judge claps at 1:05." Each stage = what's missing, where it goes, who owns it, time budget, DoD.

**Hard targets:** 12:15 wiring done · 12:30 rehearsal · 1:00 demo.

---

## Stage 0 — Already shipped (don't redo)

| ✅ | What | Where |
|---|---|---|
| Maridian static pages | login / roles / line-portal / line-detail + styles.css | `/maridian/*` on Vercel |
| Health pill | Green dot in line-detail nav, polls every 10s | `line-detail.html` nav |
| API live | `/health`, `/sim/next-defect`, `/agent/process-defect/stream`, `/agent/echo`, `/notifications` | Railway, all 200 |
| Seeded DB | 14 tables incl. new `dist_actions` + `involved_customers` | Bahar PR #24 |
| Reliability | Rate-limit retries, breach payload documented in `api/smoke_test.py` | `api/agents/runtime.py` |

---

## Stage 1 — Kill the 404 (Bahar · 15 min · do FIRST)

Every judge who clicks "Distributor Portal" on `roles.html` right now hits 404. Credibility-killer in the first 30 seconds.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Drop minimal `web/public/maridian/dist-portal.html`. Maridian nav, single "Customer Drafts" card, 3 hardcoded mock rows (subject + body preview + status chip). Match the visual language of `line-portal.html`. | Bahar | 15 min | `curl /maridian/dist-portal.html` → 200; link from `roles.html` opens a styled page, not 404. |

---

## Stage 2 — LINE → defect mapping (Matin · 10 min · blocks Stage 3)

Stage 3 needs a defect to send, matched to the line being viewed.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Read `?line=` from URL in `line-detail.html`. Add `LINE_DEFECTS` map for LINE-1..7. | Matin | 10 min | `LINE-2` viewed → payload with `defect_class: 'contamination'` ready. `console.log` confirms on page load. |

**Mapping** (from `api/sim/router.py` rotation, F-T17 breach-line confirmed):

```
LINE-1 → crack          / cosmetic
LINE-2 → contamination  / food_safety   ← breach trigger (wow demo line)
LINE-3 → burn_mark      / functional
LINE-4 → shape_variance / cosmetic
LINE-5 → size_out_of_spec / cosmetic
LINE-6 → missing_topping / cosmetic
LINE-7 → underbaked      / functional
```

---

## Stage 3 — Submit → live SSE call (Matin · 45 min · THE demo)

Today's button (`line-detail.html` line 441):

```html
<button class="btn btn-dark" onclick="showSnack('Actions confirmed successfully')">Confirm</button>
```

That snackbar is the placeholder. Real flow — **NO `/sim/next-defect` round-trip**; build the defect client-side from Stage 2:

```js
async function runAgent() {
  const line = new URLSearchParams(location.search).get('line') || 'LINE-2';
  const m = LINE_DEFECTS[line] || LINE_DEFECTS['LINE-2'];
  const payload = {
    event_id: `evt_${Date.now()}`,
    image_url: 'https://placehold.co/640x400/8b3a1a/ffffff?text=' + m.defect_class,
    defect_class: m.defect_class,
    severity_hint: m.severity_hint,
    line,
    run_id: 'BATCH-003',           // F-T17 confirmed breach
    timestamp: new Date().toISOString(),
  };

  const res = await fetch(`${API}/agent/process-defect/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      handle(parseEvent(block));  // Stage 4
    }
  }
}
```

**Reference:** `web/lib/processDefectStream.ts` is the working TS version. Mechanical port to vanilla.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Replace `Confirm`'s `onclick` with `runAgent()`. Add SSE parser. 60-sec timeout → Stage 6 fallback. | Matin | 45 min | Click Confirm → Network tab shows streaming POST → console prints `tool_call_start`, `tool_call_result`, `decision_made` as they arrive. |

---

## Stage 4 — Render the reasoning (Matin · 30 min · runs alongside Stage 3)

Surfaces that already exist on the Action tab:

- **Write panel** (line 481): contenteditable `<div class="write-area">` — perfect for live reasoning trace. Already scrollable.
- **Decide tab** (line 410–432): action rows with `onclick="pickDecide(...)"`. `decision_made` should programmatically pick the matching row.
- **Action Details box** (line 437–438): `<div id="decide-detail">` — populate with rationale + `$` recovery.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Wire SSE event types to UI: `tool_call_start` → `▸ Calling …` line in write-area; `tool_call_result` → `  ✓ done (240ms)`; `agent_thinking` → paragraph; `decision_made` → find matching `.detail-table tr` and call `pickDecide(...)`; show `$` recovery in `#decide-detail`. | Matin | 30 min | Click Confirm → write-area scrolls live reasoning; Decide tab highlights AI choice; Action Details shows real dollar recovery. |

**Pitfalls — read before coding:**

- `decision_made.data.action` is an enum (`repack`, `route_b_grade`, `discard`, `continue`, `escalate`). Table rows are labeled `Stop Line` / `Reduce Speed` / `Recalibrate Oven` / `QA Hold` / `Notify Engineer`. **Different vocabularies.** Pick a mapping you like.
- `recovery_value_usd` may be missing from agent JSON. Render `—`, not `NaN` or `undefined`.

---

## Stage 5 — Distributor portal goes live (Elham + Bahar · 35 min · parallel with 3-4)

Two halves: one read, one write.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Add `GET /distributor/drafts` to `api/main.py`. Query `dist_actions` + `involved_customers`. Return `[{subject, body, customer, status}]`. | Elham or Bahar | 20 min | `curl /distributor/drafts` → valid JSON list. |
| Replace Stage 1's hardcoded mocks in `dist-portal.html` with `fetch('/distributor/drafts')` on page load. | Bahar | 15 min | Opening `/maridian/dist-portal.html` shows real seeded drafts. After running LINE-2 agent flow, refresh shows new draft. |

**Fallback:** if endpoint slips, Stage 1 mocks already look real. Demo still works. Live wiring is "wow if it works."

---

## Stage 6 — Fixture replay safety net (Saba · 30 min · INSURANCE)

The one nobody will think to do until it's too late. Anthropic 429s at 12:55, live agent stalls, demo dies. A fixture endpoint replays a *real* pre-recorded SSE stream at realistic timing.

| Step | Owner | Time | DoD |
|---|---|---|---|
| Capture three good `/agent/process-defect/stream` runs (cosmetic / functional / breach) via `curl > fixture-<name>.txt`. Add `GET /agent/replay/<scenario>` to `api/main.py` that re-emits captured SSE bytes with original timing (`asyncio.sleep` between events). | Saba | 30 min | `curl /agent/replay/breach` streams the same event sequence a real call would. |
| In Stage 3's `runAgent()`, if no event in 8s OR total run > 60s → abort + re-call `${API}/agent/replay/breach`. Show subtle "(cached run)" hint in UI for honesty. | Matin | 10 min | Run with API down → fixture kicks in within 8s, demo still completes. |

---

## Stage 7 — Sweep + rehearsal-ready (mixed · 30 min · 12:00-12:30)

Last-mile polish, no semantics change:

| Step | Owner | Time | DoD |
|---|---|---|---|
| Copy health pill to `roles.html` and `line-portal.html`. Same pattern as line-detail. | Mahyar | 5 min | Pill visible on all three pages. |
| Snackbar messages reflect real agent output, not "Actions confirmed successfully". | Matin | 5 min | After agent run, snackbar reads e.g. "AI recommended: Recalibrate Oven · $2,044 recovery". |
| `docs/demo-script.md`: exact click sequence + narration timing. **Frame 30-40s agent latency as "watching the agent reason"** — not dead time. Include the fallback line. | Bahar | 20 min | File exists, posted to chat, walked through solo once. |
| Test on Chrome only. Safari buffers SSE differently. Document the demo-browser decision in the script. | Bahar | — | Decision documented. |

---

## Stage 8 — Rehearsal (12:30, all hands)

Run twice end-to-end on the live Vercel URL. **Bug list, not feature list.**

```
1. /maridian/login.html → enter anything → Sign in
2. roles.html → "Line Operator Portal"
3. line-portal.html → LINE-2 (red, action-required)
4. line-detail.html → "Action" tab → "Decide"
5. Click Confirm
6. Watch write-area stream reasoning (30-40s — the wow)
7. Decide tab highlights AI choice
8. Action Details shows $ recovery + rationale
9. New tab → /maridian/dist-portal.html
10. See the customer draft the agent just produced
11. End scene.
```

If that runs twice in under 4 minutes with no broken pages → **demo is shippable.**

---

## Stage 9 — Insurance (Bahar · 12:55 · 2 min)

Record a 90-sec screen capture of the working flow. Stash as `docs/demo-fallback.mp4`. If anything breaks at 1:00, play this and narrate. Only 90 sec to produce after rehearsal succeeds.

---

## Dependency graph (TL;DR)

```
Stage 1 (dist-portal stub) ────────────────────────┐
                                                    │
Stage 2 (LINE→defect map) ──┐                       │
                            ▼                       │
Stage 3 (Submit→SSE call) ──┐                       │
                            ▼                       │
Stage 4 (render events) ────┼───── Stage 7 (polish) ┼── Stage 8 (rehearse) ── Stage 9 (record) ── DEMO
                            │                       │
Stage 5 (dist-portal live) ─┘                       │
                                                    │
Stage 6 (fixture replay) ───────────────────────────┘
```

Stages 1, 2, 5, 6 run in **parallel** with different owners. Stages 3-4 are the critical path (Matin, ~75 min, finish by 11:50).

---

## Who does what right now (10:50 baseline)

| Person | Now → 12:30 | Critical? |
|---|---|---|
| **Matin** | Stage 2 (10) → Stage 3 (45) → Stage 4 (30). Done by 12:15. | **YES — the whole demo** |
| **Bahar** | Stage 1 dist-portal stub (15) → Stage 7 demo script (20). Then helps test. | Yes — second tab + script |
| **Saba** | Stage 6 fixture replay (30). Done by 11:30. | Yes — the safety net |
| **Elham** | Stage 5 endpoint (20). Helps Matin on Stage 3 SSE if needed. | Nice-to-have |
| **Mahyar** | Stage 7 health-pill copy (5) + unsticker + monitor PR queue. Run rehearsal at 12:30. | YES |
