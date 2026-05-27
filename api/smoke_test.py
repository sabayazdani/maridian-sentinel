"""Quick smoke test — runs against a live API server.

Usage:
    # Start the server first: uvicorn main:app --reload
    python api/smoke_test.py                       # local (default)
    python api/smoke_test.py https://fgf-sentinel-api-production.up.railway.app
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


print(f"\nFGF Sentinel smoke test → {BASE}\n")

# ── /health ──────────────────────────────────────────────────────────────────
try:
    with urllib.request.urlopen(f"{BASE}/health", timeout=5) as r:
        body = json.loads(r.read())
    check("/health returns 200", r.status == 200, str(r.status))
    check('/health body is {"ok": true}', body == {"ok": True}, str(body))
except Exception as e:
    check("/health reachable", False, str(e))
    check('/health body is {"ok": true}', False, "skipped")

# ── /agent/echo SSE stream ────────────────────────────────────────────────────
try:
    payload = json.dumps({"message": "smoke"}).encode()
    req = urllib.request.Request(
        f"{BASE}/agent/echo",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        content_type = r.headers.get("Content-Type", "")
        raw = r.read().decode()

    check("/agent/echo returns 200", r.status == 200, str(r.status))
    check("/agent/echo Content-Type is text/event-stream", "text/event-stream" in content_type, content_type)
    check("/agent/echo body contains 'echo:smoke'", "echo:smoke" in raw, repr(raw[:120]))
    check("/agent/echo body contains 'done'", "done" in raw, repr(raw[:120]))
except Exception as e:
    for label in ("/agent/echo returns 200", "/agent/echo SSE content-type", "/agent/echo body"):
        check(label, False, str(e))

# ── summary ───────────────────────────────────────────────────────────────────
total = PASS + FAIL
print(f"\n{PASS}/{total} passed", "✓" if FAIL == 0 else f"— {FAIL} failed")
sys.exit(0 if FAIL == 0 else 1)
