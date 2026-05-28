"""Quick smoke test — runs against a live API server.

Usage:
    # Start the server first: uvicorn main:app --reload
    python api/smoke_test.py                       # local (default)
    python api/smoke_test.py https://fgf-sentinel-api-production.up.railway.app

F-T17 breach payload (BATCH-003 = Loblaws/SKU-004/LINE-3, defect_rate=4% > threshold=3%):

    curl -X POST https://fgf-sentinel-api-production.up.railway.app/agent/process-defect/stream \\
      -H "Content-Type: application/json" \\
      -d '{
        "event_id": "evt_breach_demo_001",
        "image_url": "https://placehold.co/400x300/a32d2d/ffffff?text=contamination",
        "defect_class": "contamination",
        "severity_hint": "food_safety",
        "line": "LINE-3",
        "run_id": "BATCH-003",
        "timestamp": "2026-05-28T09:14:33Z"
      }'

Expected SSE events in order:
  tool_call_start / tool_call_result  (x13 across all agents)
  agent_thinking                      (x6 across all agents)
  decision_made                       {action, confidence, recovery_value_usd, reasoning}
  batch_updated                       {batch_id, breached: true, fulfillment_pct, ...}
  recovery_proposed                   [{type, units, cost_estimate_usd, recommended, ...}]
  draft_ready                         {customer, subject, body, ready_to_send: false}
  done

Non-breach payload (BATCH-001 = Loblaws/SKU-001/LINE-1, defect_rate=3.4% < threshold=4%):

    curl -X POST https://fgf-sentinel-api-production.up.railway.app/agent/process-defect/stream \\
      -H "Content-Type: application/json" \\
      -d '{
        "event_id": "evt_cosmetic_demo_001",
        "image_url": "https://placehold.co/400x300/27500a/ffffff?text=crack",
        "defect_class": "crack",
        "severity_hint": "cosmetic",
        "line": "LINE-1",
        "run_id": "BATCH-001",
        "timestamp": "2026-05-28T09:00:00Z"
      }'

Expected SSE events: same but NO batch_updated/recovery_proposed/draft_ready (no breach).
"""

from __future__ import annotations

import sys
import urllib.request
import json

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
PASS = 0
FAIL = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))
    if ok:
        PASS += 1
    else:
        FAIL += 1


def _post_sse(path: str, payload: dict, timeout: int = 30) -> tuple[int, str]:
    """POST JSON, read full SSE response. Returns (status, body)."""
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode()


def _sse_event_types(body: str) -> list[str]:
    """Extract all 'event: <type>' values from an SSE body."""
    types = []
    for line in body.splitlines():
        if line.startswith("event:"):
            types.append(line.split(":", 1)[1].strip())
    return types


print(f"\nFGF Sentinel smoke test → {BASE}\n")

# ── /health ──────────────────────────────────────────────────────────────────
print("── /health")
try:
    with urllib.request.urlopen(f"{BASE}/health", timeout=5) as r:
        body = json.loads(r.read())
    check("/health returns 200", r.status == 200, str(r.status))
    check('/health body is {"ok": true}', body == {"ok": True}, str(body))
except Exception as e:
    check("/health reachable", False, str(e))
    check('/health body is {"ok": true}', False, "skipped")

# ── /agent/echo SSE stream ────────────────────────────────────────────────────
print("\n── /agent/echo")
try:
    status, raw = _post_sse("/agent/echo", {"message": "smoke"}, timeout=10)
    check("/agent/echo returns 200", status == 200, str(status))
    check("/agent/echo body contains 'echo:smoke'", "echo:smoke" in raw, repr(raw[:120]))
    check("/agent/echo body contains 'done'", "done" in raw, repr(raw[:120]))
except Exception as e:
    for label in ("/agent/echo 200", "/agent/echo echo body", "/agent/echo done"):
        check(label, False, str(e))

# ── /sim/next-defect ─────────────────────────────────────────────────────────
print("\n── /sim/next-defect")
try:
    data = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{BASE}/sim/next-defect",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        evt = json.loads(r.read())
    check("/sim/next-defect returns 200", r.status == 200, str(r.status))
    check("has event_id", bool(evt.get("event_id")), str(evt.get("event_id")))
    check("has defect_class", bool(evt.get("defect_class")), str(evt.get("defect_class")))
    check("has run_id", bool(evt.get("run_id")), str(evt.get("run_id")))
except Exception as e:
    for label in ("/sim/next-defect 200", "has event_id", "has defect_class", "has run_id"):
        check(label, False, str(e))

# ── F-T17: non-breach path (BATCH-001, crack/cosmetic) ───────────────────────
print("\n── /agent/process-defect/stream  [non-breach: BATCH-001 crack]")
NON_BREACH_PAYLOAD = {
    "event_id": "evt_cosmetic_smoke_001",
    "image_url": "https://placehold.co/400x300/27500a/ffffff?text=crack",
    "defect_class": "crack",
    "severity_hint": "cosmetic",
    "line": "LINE-1",
    "run_id": "BATCH-001",
    "timestamp": "2026-05-28T09:00:00Z",
}
try:
    status, raw = _post_sse("/agent/process-defect/stream", NON_BREACH_PAYLOAD, timeout=60)
    event_types = _sse_event_types(raw)
    check("returns 200", status == 200, str(status))
    check("decision_made fires", "decision_made" in event_types, str(event_types))
    check("done fires", "done" in event_types, str(event_types))
    check("no error event", "error" not in event_types, str(event_types))
    check("no breach events (correct)", "recovery_proposed" not in event_types, str(event_types))
except Exception as e:
    for label in ("200", "decision_made", "done", "no error", "no breach events"):
        check(f"non-breach: {label}", False, str(e))

# ── F-T17: breach path (BATCH-003, contamination/food_safety) ────────────────
print("\n── /agent/process-defect/stream  [breach: BATCH-003 contamination]")
BREACH_PAYLOAD = {
    "event_id": "evt_breach_smoke_001",
    "image_url": "https://placehold.co/400x300/a32d2d/ffffff?text=contamination",
    "defect_class": "contamination",
    "severity_hint": "food_safety",
    "line": "LINE-3",
    "run_id": "BATCH-003",
    "timestamp": "2026-05-28T09:14:33Z",
}
try:
    status, raw = _post_sse("/agent/process-defect/stream", BREACH_PAYLOAD, timeout=60)
    event_types = _sse_event_types(raw)

    check("returns 200", status == 200, str(status))
    check("decision_made fires", "decision_made" in event_types, str(event_types))
    check("batch_updated fires", "batch_updated" in event_types, str(event_types))
    check("recovery_proposed fires", "recovery_proposed" in event_types, str(event_types))
    check("draft_ready fires", "draft_ready" in event_types, str(event_types))
    check("done fires", "done" in event_types, str(event_types))
    check("no error event", "error" not in event_types, str(event_types))

    # Validate batch_updated payload has breached:true
    for line in raw.splitlines():
        if line.startswith("data:") and "breached" in line:
            try:
                data = json.loads(line[5:].strip())
                check("batch_updated.breached is true", data.get("breached") is True, str(data.get("breached")))
            except Exception:
                pass
            break

    # Validate draft_ready has ready_to_send:false
    lines = raw.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "event: draft_ready" and i + 1 < len(lines):
            try:
                data = json.loads(lines[i + 1][5:].strip())
                check("draft_ready.ready_to_send is false", data.get("ready_to_send") is False, str(data.get("ready_to_send")))
            except Exception:
                pass
            break

except Exception as e:
    for label in ("200", "decision_made", "batch_updated", "recovery_proposed", "draft_ready", "done", "no error"):
        check(f"breach: {label}", False, str(e))

# ── summary ───────────────────────────────────────────────────────────────────
total = PASS + FAIL
print(f"\n{PASS}/{total} passed", "✓" if FAIL == 0 else f"— {FAIL} failed")
sys.exit(0 if FAIL == 0 else 1)
