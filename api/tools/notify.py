"""E3-T13 — notify tool.

Pushes a notification to an in-memory queue that the FE can poll via GET /notifications.
Notifications are categorized by role (line_lead, qa_manager, account_manager, supervisor).

The queue is module-level; it survives the process lifetime but resets on restart.
For the demo, this is sufficient — no persistence needed.
"""

from __future__ import annotations

from datetime import datetime, timezone
from collections import deque
from typing import Any

# Capped queue: keep the last 200 notifications in memory
_QUEUE: deque[dict[str, Any]] = deque(maxlen=200)
_COUNTER = 0

VALID_ROLES = frozenset(["line_lead", "qa_manager", "account_manager", "supervisor", "all"])


def notify(role: str, message: str, context: dict | None = None) -> dict:
    """Push a notification to the in-memory queue.

    Args:
        role: Target role — 'line_lead' | 'qa_manager' | 'account_manager'
              | 'supervisor' | 'all'.
        message: Human-readable notification message.
        context: Optional JSON-serializable context dict (batch_id, action, etc.).

    Returns:
        {notification_id, role, message, created_at, queued: true}
    """
    global _COUNTER

    if role not in VALID_ROLES:
        return {
            "error": f"invalid role '{role}'",
            "valid_roles": sorted(VALID_ROLES),
        }

    _COUNTER += 1
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    entry: dict[str, Any] = {
        "notification_id": _COUNTER,
        "role": role,
        "message": message,
        "context": context or {},
        "created_at": created_at,
        "read": False,
    }
    _QUEUE.appendleft(entry)

    return {
        "notification_id": _COUNTER,
        "role": role,
        "message": message,
        "created_at": created_at,
        "queued": True,
    }


def get_notifications(role: str | None = None, unread_only: bool = False) -> list[dict]:
    """Return queued notifications, optionally filtered by role and read status."""
    items = list(_QUEUE)
    if role and role != "all":
        items = [n for n in items if n["role"] in (role, "all")]
    if unread_only:
        items = [n for n in items if not n["read"]]
    return items


def mark_read(notification_id: int) -> bool:
    """Mark a notification as read. Returns True if found."""
    for entry in _QUEUE:
        if entry["notification_id"] == notification_id:
            entry["read"] = True
            return True
    return False


NOTIFY_SPEC: dict = {
    "name": "notify",
    "description": (
        "Push a notification to the role-based notification queue. "
        "Use this to alert line leads, QA managers, account managers, or supervisors. "
        "The FE polls GET /notifications for real-time display."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "role": {
                "type": "string",
                "description": "Target role for the notification.",
                "enum": ["line_lead", "qa_manager", "account_manager", "supervisor", "all"],
            },
            "message": {
                "type": "string",
                "description": "Human-readable notification message.",
            },
            "context": {
                "type": "object",
                "description": "Optional context dict (e.g. {batch_id, action, severity}).",
            },
        },
        "required": ["role", "message"],
    },
}
