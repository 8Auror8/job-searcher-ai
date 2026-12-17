"""Keeps warnings, errors and admin actions so admins can read them in the app.

A structlog processor copies matching events into an in-memory buffer, and the
request middleware writes that buffer to the database after each request. Only
safe fields are kept: ids, codes and counts. Emails, tokens, free text and
tracebacks are never stored (docs/legal.md, section 4).
"""

import sys
from collections import deque
from collections.abc import MutableMapping
from datetime import timedelta
from typing import Any

import structlog
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow

RETENTION_DAYS = 30
CAPTURED_LEVELS = {"warning", "error", "critical"}
CAPTURED_EVENTS = {"admin_action"}  # info-level events worth keeping as an audit trail

_IGNORED = {"event_log_flush_failed"}  # never capture our own failures (no loops)
_RESERVED = {"event", "level", "timestamp", "request_id", "exc_info", "stack_info"}
_SENSITIVE = {"to", "email", "text", "html", "token", "password", "link", "content", "cv"}
_MAX_LEN = 200

_buffer: deque[dict[str, Any]] = deque(maxlen=1000)
log = structlog.get_logger()


def _safe(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float):
        return value
    return str(value)[:_MAX_LEN]


def _error_name(exc_info: Any) -> str | None:
    if isinstance(exc_info, BaseException):
        exc: BaseException | None = exc_info
    elif isinstance(exc_info, tuple):
        exc = exc_info[1]
    else:
        exc = sys.exc_info()[1]
    return type(exc).__name__ if exc else None


def capture_event(
    _logger: Any, method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """structlog processor: buffer the event if it should be kept. Never changes it."""
    level = str(event_dict.get("level", method_name))
    event = str(event_dict.get("event", ""))
    if event in _IGNORED or (level not in CAPTURED_LEVELS and event not in CAPTURED_EVENTS):
        return event_dict
    details = {
        key: _safe(value)
        for key, value in event_dict.items()
        if key not in _RESERVED and key not in _SENSITIVE
    }
    if event_dict.get("exc_info") and "error" not in details:
        details["error"] = _error_name(event_dict["exc_info"])
    request_id = event_dict.get("request_id")
    _buffer.append(
        {
            "created_at": utcnow(),
            "level": "error" if level == "critical" else level,
            "event": event[:64],
            "request_id": str(request_id)[:64] if request_id else None,
            "details": details,
        }
    )
    return event_dict


async def flush_events(session: AsyncSession) -> None:
    """Write the buffered events. A failure here must never break the request."""
    from app.models import LogEvent  # local import: app.models imports app.core

    if not _buffer:
        return
    items = [_buffer.popleft() for _ in range(len(_buffer))]
    try:
        session.add_all(LogEvent(**item) for item in items)
        await session.commit()
    except Exception as exc:  # observability must never take the app down
        await session.rollback()
        log.warning("event_log_flush_failed", error=type(exc).__name__, lost=len(items))


async def purge_old_events(session: AsyncSession) -> None:
    from app.models import LogEvent

    cutoff = utcnow() - timedelta(days=RETENTION_DAYS)
    await session.execute(delete(LogEvent).where(LogEvent.created_at < cutoff))


def clear_buffer() -> None:
    """Tests only: start each test without events from the previous one."""
    _buffer.clear()
