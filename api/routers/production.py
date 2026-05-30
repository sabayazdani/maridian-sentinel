"""Production-floor API routes — lines, problems, and their sub-resources.

Endpoints:
  GET /lines                              — all lines with safe/need_action status
  GET /lines/{line_id}/problems           — problems for a line (active by default)
  GET /problems/{problem_id}              — problem detail + batch metrics
  GET /problems/{problem_id}/actions      — action options for a problem
  GET /problems/{problem_id}/involved-people  — staff assigned to the problem
  GET /problems/{problem_id}/notify       — notify list with availability
  GET /problems/{problem_id}/impact       — cost/SLA impact metrics
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Annotated, Optional

import mailtrap as mt
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agents.orchestrator import stream_orchestrator
from agents.runtime import StreamEvent
from db.connection import get_db_conn

router = APIRouter()

# Mailtrap config is read from env. The /send-email endpoint returns 503 when
# unconfigured so the rest of the API still works in dev or fresh clones.
_MAILTRAP_TOKEN  = os.getenv("MAILTRAP_TOKEN", "")
_SENDER_EMAIL    = os.getenv("MAILTRAP_SENDER_EMAIL", "hello@demomailtrap.co")
_SENDER_NAME     = os.getenv("MAILTRAP_SENDER_NAME", "Maridian Sentinel")
_TEST_RECIPIENT  = os.getenv("MAILTRAP_TEST_RECIPIENT", "")


# ── /lines ───────────────────────────────────────────────────────────────────

@router.get("/lines")
def list_lines() -> list[dict]:
    """All production lines with current safe/need_action status."""
    with get_db_conn() as db:
        rows = db.execute(
            "SELECT line_id, status FROM line_status ORDER BY line_id"
        ).fetchall()
    return [dict(r) for r in rows]


# ── /lines/{line_id}/problems ─────────────────────────────────────────────────

@router.get("/lines/{line_id}/problems")
def list_line_problems(
    line_id: str,
    status: Annotated[Optional[str], Query(description="Filter by status: open, in_progress, resolved")] = None,
) -> list[dict]:
    """Problems for a production line, newest first. Defaults to active (non-resolved)."""
    with get_db_conn() as db:
        if status:
            rows = db.execute(
                "SELECT * FROM problems WHERE line_id = ? AND status = ? ORDER BY created_at DESC",
                (line_id, status),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM problems WHERE line_id = ? AND status != 'resolved' ORDER BY created_at DESC",
                (line_id,),
            ).fetchall()
    if not rows:
        return []
    result = []
    for r in rows:
        d = dict(r)
        d["users"] = json.loads(d["users"])
        d["customers"] = json.loads(d["customers"])
        result.append(d)
    return result


# ── /problems/{problem_id} ────────────────────────────────────────────────────

@router.get("/problems/{problem_id}")
def get_problem(problem_id: str) -> dict:
    """Problem detail joined with its active batch, product, and customer."""
    with get_db_conn() as db:
        prob = db.execute(
            "SELECT * FROM problems WHERE problem_id = ?", (problem_id,)
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")
        prob = dict(prob)
        prob["users"] = json.loads(prob["users"])
        prob["customers"] = json.loads(prob["customers"])

        # Direct product lookup for the problem's own SKU — independent of whatever
        # batch happens to be running on the line right now.
        prod_row = db.execute(
            "SELECT * FROM products WHERE sku_id = ?", (prob["sku_id"],)
        ).fetchone()

        batch = _fetch_batch(db, prob["sku_id"], prob["line_id"])

    if prod_row:
        p = dict(prod_row)
        prob["product"] = {
            "sku_id": p["sku_id"],
            "name": p["name"],
            "category": p["category"],
            "shape": p["shape"],
            "weight_target_g": p["weight_target_g"],
            "weight_tolerance_g": p["weight_tolerance_g"],
            "pack_format": p["pack_format"],
            "ingredients": json.loads(p["ingredients"]),
            "production_desc": p["production_desc"],
            "daily_production_qty": p["daily_production_qty"],
            "price_per_unit_cad": p["price_per_unit_cad"],
            "line": json.loads(p["line"]),
            "customers": json.loads(p["customers"]),
        }
    else:
        prob["product"] = None

    if batch:
        b = dict(batch)
        defect_rate = round(100.0 * b["defect_qty"] / b["produced_qty"], 2) if b["produced_qty"] else 0
        sla_pct = round(b["max_defect_pct"] * 100, 1) if b["max_defect_pct"] else None
        prob["batch"] = {
            "batch_id": b["batch_id"],
            "status": b["status"],
            "target_qty": b["target_qty"],
            "produced_qty": b["produced_qty"],
            "defect_qty": b["defect_qty"],
            "defect_rate_pct": defect_rate,
            "fulfillment_pct": round(100.0 * b["produced_qty"] / b["target_qty"], 1) if b["target_qty"] else 0,
            "started_at": b["started_at"],
            "expected_completion": b["expected_completion"],
            "product_name": b["product_name"],
            "price_per_unit_cad": b["price_per_unit_cad"],
            "customer_name": b["customer_name"],
            "customer_type": b["customer_type"],
            "sla_max_defect_pct": sla_pct,
            "sla_breached": (defect_rate > sla_pct) if sla_pct is not None else None,
            "repack_approved": bool(b["repack_approved"]),
            "b_grade_approved": bool(b["b_grade_approved"]),
        }
    else:
        prob["batch"] = None

    return prob


# ── /problems/{problem_id}/actions ────────────────────────────────────────────

@router.get("/problems/{problem_id}/actions")
def get_problem_actions(problem_id: str) -> list[dict]:
    """Action options for a problem, ordered good → semigood → bad."""
    with get_db_conn() as db:
        _assert_problem_exists(db, problem_id)
        rows = db.execute(
            """
            SELECT id, name, work, quality
            FROM actions
            WHERE problem_id = ?
            ORDER BY CASE quality WHEN 'good' THEN 1 WHEN 'semigood' THEN 2 ELSE 3 END
            """,
            (problem_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── /problems/{problem_id}/involved-people ────────────────────────────────────

@router.get("/problems/{problem_id}/involved-people")
def get_involved_people(problem_id: str) -> list[dict]:
    """Staff assigned to a problem, ordered high → mid → low priority."""
    with get_db_conn() as db:
        _assert_problem_exists(db, problem_id)
        rows = db.execute(
            """
            SELECT id, name, role, station, priority
            FROM involved_people
            WHERE problem_id = ?
            ORDER BY CASE priority WHEN 'high' THEN 1 WHEN 'mid' THEN 2 ELSE 3 END
            """,
            (problem_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── /problems/{problem_id}/notify ─────────────────────────────────────────────

@router.get("/problems/{problem_id}/notify")
def get_notify_people(problem_id: str) -> list[dict]:
    """Notification list for a problem with live availability."""
    with get_db_conn() as db:
        _assert_problem_exists(db, problem_id)
        rows = db.execute(
            """
            SELECT id, name, role, availability, responsibility
            FROM notify_people
            WHERE problem_id = ?
            ORDER BY CASE responsibility WHEN 'oncall' THEN 1 WHEN 'primary' THEN 2 ELSE 3 END
            """,
            (problem_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── /problems/{problem_id}/impact ─────────────────────────────────────────────

@router.get("/problems/{problem_id}/impact")
def get_problem_impact(problem_id: str) -> dict:
    """Cost and SLA impact metrics for a problem."""
    with get_db_conn() as db:
        prob = db.execute(
            "SELECT sku_id, line_id FROM problems WHERE problem_id = ?", (problem_id,)
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")

        row = _fetch_batch(db, prob["sku_id"], prob["line_id"])

        sev_rows: list = []
        if row:
            sev_rows = db.execute(
                """
                SELECT severity, COUNT(*) AS cnt
                FROM qc_results WHERE batch_id = ?
                GROUP BY severity
                """,
                (dict(row)["batch_id"],),
            ).fetchall()

    if not row:
        return {"error": "No batch found for this problem"}

    r = dict(row)
    defect_qty = r["defect_qty"]
    produced_qty = r["produced_qty"]
    price = r["price_per_unit_cad"] or 0.0
    weight_g = r.get("weight_target_g") or 0.0
    defect_rate = round(100.0 * defect_qty / produced_qty, 2) if produced_qty else 0
    sla_pct = round(r["max_defect_pct"] * 100, 1) if r["max_defect_pct"] else None

    direct_loss = round(defect_qty * price, 2)
    food_waste_kg = round(defect_qty * weight_g / 1000, 2)
    co2e_kg = round(food_waste_kg * 1.2, 2)

    sev_dist = {s["severity"]: s["cnt"] for s in sev_rows}
    food_safety_units = sev_dist.get("food_safety", 0)
    health_risk = (
        "high" if food_safety_units > 0
        else "moderate" if sev_dist.get("functional", 0) > 0
        else "low"
    )

    return {
        "defect_qty": defect_qty,
        "defect_rate_pct": defect_rate,
        "sla_max_defect_pct": sla_pct,
        "sla_breached": (defect_rate > sla_pct) if sla_pct is not None else None,
        "customer_name": r["customer_name"],
        "customer_importance": r["customer_importance"],
        "repack_approved": bool(r["repack_approved"]),
        "b_grade_approved": bool(r["b_grade_approved"]),
        "financial": {
            "price_per_unit_cad": price,
            "direct_loss_cad": direct_loss,
        },
        "health_risk": health_risk,
        "food_safety_units": food_safety_units,
        "weight_target_g": weight_g,
        "food_waste_kg": food_waste_kg,
        "co2e_kg": co2e_kg,
    }


# ── /problems/{problem_id}/qc ────────────────────────────────────────────────

@router.get("/problems/{problem_id}/qc")
def get_problem_qc(problem_id: str) -> dict:
    """QC defect event summary from qc_results for the batch linked to this problem.

    Powers the Technical Line Details tab in the frontend.
    Returns defect counts by type and severity, recent events, and the time
    range over which defects were recorded.
    """
    with get_db_conn() as db:
        prob = db.execute(
            "SELECT sku_id, line_id FROM problems WHERE problem_id = ?",
            (problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")

        batch = _fetch_batch(db, prob["sku_id"], prob["line_id"])
        if not batch:
            return {"error": "No batch found for this problem"}

        batch_id = dict(batch)["batch_id"]

        by_type = db.execute(
            """
            SELECT defect_type, COUNT(*) AS count
            FROM qc_results WHERE batch_id = ?
            GROUP BY defect_type ORDER BY count DESC
            """,
            (batch_id,),
        ).fetchall()

        by_sev = db.execute(
            """
            SELECT severity, COUNT(*) AS count
            FROM qc_results WHERE batch_id = ?
            GROUP BY severity
            """,
            (batch_id,),
        ).fetchall()

        recent = db.execute(
            """
            SELECT defect_type, severity, confidence_score, timestamp
            FROM qc_results WHERE batch_id = ?
            ORDER BY timestamp DESC LIMIT 10
            """,
            (batch_id,),
        ).fetchall()

        summary = db.execute(
            """
            SELECT MIN(timestamp) AS first_seen,
                   MAX(timestamp) AS last_seen,
                   COUNT(*)       AS total_events
            FROM qc_results WHERE batch_id = ?
            """,
            (batch_id,),
        ).fetchone()

    return {
        "batch_id": batch_id,
        "by_type": [dict(r) for r in by_type],
        "by_severity": {r["severity"]: r["count"] for r in by_sev},
        "recent_events": [dict(r) for r in recent],
        "first_seen": summary["first_seen"] if summary else None,
        "last_seen": summary["last_seen"] if summary else None,
        "total_events": summary["total_events"] if summary else 0,
    }


# ── /problems/{problem_id}/analyze/stream ─────────────────────────────────────

@router.post("/problems/{problem_id}/analyze/stream")
async def analyze_problem(problem_id: str) -> StreamingResponse:
    """Run the 5-agent pipeline for this problem and stream SSE events.

    Builds a defect event from the problem's batch + highest-confidence QC
    result, then runs the full Triage→Options→Scorer→Decision chain.
    The Decision agent calls log_decision internally, so the result is
    persisted to decision_log automatically.
    """
    with get_db_conn() as db:
        prob = db.execute(
            "SELECT * FROM problems WHERE problem_id = ?", (problem_id,)
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")
        prob = dict(prob)

        # Try exact SKU+line match first; fall back to any active batch on the line
        batch = db.execute(
            """
            SELECT * FROM batches
            WHERE sku_id = ? AND line_id = ?
            ORDER BY started_at DESC LIMIT 1
            """,
            (prob["sku_id"], prob["line_id"]),
        ).fetchone()
        if not batch:
            batch = db.execute(
                """
                SELECT * FROM batches
                WHERE line_id = ? AND status != 'completed'
                ORDER BY started_at DESC LIMIT 1
                """,
                (prob["line_id"],),
            ).fetchone()
        if not batch:
            raise HTTPException(status_code=404, detail="No batch found for this line")
        batch = dict(batch)

        defect = db.execute(
            """
            SELECT defect_type, severity, confidence_score
            FROM qc_results WHERE batch_id = ?
            ORDER BY confidence_score DESC LIMIT 1
            """,
            (batch["batch_id"],),
        ).fetchone()

    if not defect:
        raise HTTPException(status_code=404, detail="No QC defect data for this batch")

    event = {
        "event_id": f"prob_{problem_id}",
        "image_url": "",
        "defect_class": defect["defect_type"],
        "severity_hint": defect["severity"],
        "line": prob["line_id"],
        "run_id": batch["batch_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "problem_description": prob.get("description", ""),
    }

    def _sse(evt: StreamEvent) -> str:
        return f"event: {evt.type}\ndata: {json.dumps(evt.data)}\n\n"

    async def gen():
        try:
            async for evt in stream_orchestrator(event):
                yield _sse(evt)
        except Exception as exc:
            yield _sse(StreamEvent("error", {"message": str(exc)}))

    return StreamingResponse(gen(), media_type="text/event-stream")


# ── /problems/{problem_id}/decision ──────────────────────────────────────────

@router.get("/problems/{problem_id}/decision")
def get_problem_decision(problem_id: str) -> dict:
    """Latest agent decision from decision_log for the batch linked to this problem."""
    with get_db_conn() as db:
        prob = db.execute(
            "SELECT sku_id, line_id FROM problems WHERE problem_id = ?", (problem_id,)
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")

        row = db.execute(
            """
            SELECT dl.decision_id, dl.batch_id, dl.recommended_action,
                   dl.reasoning, dl.status, dl.created_at
            FROM decision_log dl
            JOIN batches b ON b.batch_id = dl.batch_id
            WHERE b.line_id = ?
            ORDER BY dl.created_at DESC
            LIMIT 1
            """,
            (prob["line_id"],),
        ).fetchone()

    if not row:
        return {"decision": None}
    return {"decision": dict(row)}


# ── /decisions/{decision_id}/status ──────────────────────────────────────────

class DecisionStatusUpdate(BaseModel):
    status: str
    override_action: Optional[str] = None


@router.patch("/decisions/{decision_id}/status")
def update_decision_status(decision_id: int, body: DecisionStatusUpdate) -> dict:
    """Accept or override an agent decision."""
    if body.status not in ("accepted", "overridden"):
        raise HTTPException(status_code=400, detail="status must be 'accepted' or 'overridden'")

    with get_db_conn() as db:
        row = db.execute(
            "SELECT 1 FROM decision_log WHERE decision_id = ?", (decision_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Decision not found")
        db.execute(
            "UPDATE decision_log SET status = ? WHERE decision_id = ?",
            (body.status, decision_id),
        )

    return {"decision_id": decision_id, "status": body.status}


# ── /notifications/send-email ────────────────────────────────────────────────

class EmailNotificationRequest(BaseModel):
    recipient_name: str
    recipient_role: str
    line_id: str
    problem_id: str
    problem_description: str
    actions: list[str]


@router.post("/notifications/send-email")
def send_notification_email(req: EmailNotificationRequest) -> dict:
    """Send an email notification to a staff member about an active quality issue."""
    action_lines = "\n".join(f"  • {a}" for a in req.actions) if req.actions else "  • No actions specified"

    body = f"""\
Dear {req.recipient_name},

This is an automated alert from the Maridian Sentinel quality monitoring system.
Your attention is required as {req.recipient_role} for an active issue on {req.line_id}.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ISSUE — {req.problem_id} on {req.line_id}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{req.problem_description}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RECOMMENDED ACTIONS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{action_lines}

Please review this issue promptly and coordinate with your team.
You can view the full incident in the Line Operator Portal:
http://localhost:5501/line-detail.html?line={req.line_id}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Maridian Group — Sentinel Quality System
This is an automated notification. Do not reply to this email.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

    # Graceful skip if Mailtrap isn't configured (dev, fresh clones, CI).
    if not _MAILTRAP_TOKEN or not _TEST_RECIPIENT:
        raise HTTPException(
            status_code=503,
            detail=(
                "Email delivery disabled: set MAILTRAP_TOKEN and "
                "MAILTRAP_TEST_RECIPIENT in your environment to enable."
            ),
        )

    subject = f"[Action Required] Quality Issue on {req.line_id} — {req.problem_id}"

    mail = mt.Mail(
        sender=mt.Address(email=_SENDER_EMAIL, name=_SENDER_NAME),
        to=[mt.Address(email=_TEST_RECIPIENT)],
        subject=subject,
        text=body,
    )

    try:
        client = mt.MailtrapClient(token=_MAILTRAP_TOKEN)
        client.send(mail)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Email failed: {exc}")

    return {"sent": True, "recipient_name": req.recipient_name, "to": _TEST_RECIPIENT}


# ── helpers ───────────────────────────────────────────────────────────────────

def _fetch_batch(db, sku_id: str, line_id: str):
    """Return the best available batch row for a problem.

    Tries exact SKU + line first; falls back to any non-completed batch on
    the same line (needed when a problem's SKU has no dedicated batch yet).
    """
    _BATCH_SQL = """
        SELECT b.*, p.name AS product_name, p.price_per_unit_cad, p.weight_target_g,
               c.name AS customer_name, c.type AS customer_type,
               c.importance AS customer_importance,
               cs.max_defect_pct, cs.repack_approved, cs.b_grade_approved
        FROM batches b
        JOIN products p ON p.sku_id = b.sku_id
        JOIN customers c ON c.customer_id = b.customer_id
        LEFT JOIN customer_specs cs
               ON cs.customer_id = b.customer_id AND cs.sku_id = b.sku_id
        WHERE {where}
        ORDER BY b.started_at DESC
        LIMIT 1
    """
    row = db.execute(
        _BATCH_SQL.format(where="b.sku_id = ? AND b.line_id = ?"),
        (sku_id, line_id),
    ).fetchone()
    if not row:
        row = db.execute(
            _BATCH_SQL.format(where="b.line_id = ? AND b.status != 'completed'"),
            (line_id,),
        ).fetchone()
    return row


def _assert_problem_exists(db, problem_id: str) -> None:
    row = db.execute(
        "SELECT 1 FROM problems WHERE problem_id = ?", (problem_id,)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Problem not found")
