"""FGF Sentinel API entrypoint. FastAPI app, deployed to Railway."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import json

from agents.orchestrator import stream_orchestrator
from agents.runtime import StreamEvent
from db.connection import init_db
from routers.distributor import router as distributor_router
from routers.production import router as production_router
from sim.router import router as sim_router
from tools.notify import get_notifications, mark_read

# Configure app logging once at startup (E1-T6). Without this, app loggers
# default to WARNING and INFO tool logs are dropped. LOG_LEVEL env overrides.
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

_log = logging.getLogger("sentinel")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init_db() is resilient (logs, never raises). Keep startup non-fatal so a
    # DB issue can't take the whole API down mid-demo — /health stays up.
    try:
        init_db()
    except Exception as exc:  # defense-in-depth; init_db already swallows
        _log.error("DB init failed (continuing): %s", exc)
    yield


app = FastAPI(title="FGF Sentinel API", version="0.1.0", lifespan=lifespan)
app.include_router(sim_router)
app.include_router(production_router)
app.include_router(distributor_router)


def _cors_origins() -> list[str]:
    env = os.getenv("CORS_ORIGINS", "")
    if env:
        return [o.strip() for o in env.split(",") if o.strip()]
    # Permissive default for local dev; tighten via CORS_ORIGINS env in prod.
    return ["http://localhost:3000", "*"]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, bool]:
    return {"ok": True}


class EchoRequest(BaseModel):
    message: str


@app.post("/agent/echo")
async def agent_echo(req: EchoRequest) -> StreamingResponse:
    """Hello-world SSE stream for E1-T5. Streams 'thinking...' then 'done'."""

    async def gen():
        yield "data: thinking...\n\n"
        await asyncio.sleep(0.4)
        yield f"data: echo:{req.message}\n\n"
        await asyncio.sleep(0.2)
        yield "data: done\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# ── Agent pipeline SSE endpoint (E4-T6 + E4-T9) ──────────────────────────────

class ProcessDefectRequest(BaseModel):
    event_id: str
    image_url: str
    defect_class: str
    severity_hint: str
    line: str
    run_id: str
    timestamp: str


def _sse(evt: StreamEvent) -> str:
    return f"event: {evt.type}\ndata: {json.dumps(evt.data)}\n\n"


@app.post("/agent/process-defect/stream")
async def process_defect_stream(req: ProcessDefectRequest) -> StreamingResponse:
    """Run the full agent pipeline and stream SSE events to the UI."""
    event = req.model_dump()

    async def gen():
        try:
            async for evt in stream_orchestrator(event):
                yield _sse(evt)
        except Exception as exc:
            yield _sse(StreamEvent("error", {"message": str(exc)}))

    return StreamingResponse(gen(), media_type="text/event-stream")


# ── E3-T13 notifications endpoints ───────────────────────────────────────────

@app.get("/notifications")
async def list_notifications(
    role: str | None = None,
    unread_only: bool = False,
) -> list[dict]:
    """Return queued notifications, optionally filtered by role."""
    return get_notifications(role=role, unread_only=unread_only)


@app.patch("/notifications/{notification_id}/read")
async def read_notification(notification_id: int) -> dict:
    """Mark a notification as read."""
    found = mark_read(notification_id)
    return {"notification_id": notification_id, "marked_read": found}
