import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, field_validator

from app.core.db import as_utc
from app.schemas.auth import EmailIn


class AdminStats(BaseModel):
    total: int
    verified: int
    active_last_30_days: int
    deactivated: int
    pending_invitations: int
    admins: int


class AdminUserOut(BaseModel):
    """What an admin sees about an account. Never CV content or job data (legal.md, section 4)."""

    id: uuid.UUID
    email: str
    role: str
    is_verified: bool
    is_active: bool
    pending_invitation: bool
    created_at: datetime
    last_login_at: datetime | None
    cv_count: int


class AdminUserPage(BaseModel):
    items: list[AdminUserOut]
    total: int
    page: int
    page_size: int


class InviteIn(EmailIn):
    pass


class LogEventOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    level: str
    event: str
    request_id: str | None
    details: dict[str, Any]

    @field_validator("created_at")
    @classmethod
    def _utc(cls, value: datetime) -> datetime:
        return as_utc(value)  # SQLite returns naive datetimes; the browser needs the zone


class LogEventPage(BaseModel):
    items: list[LogEventOut]
    total: int
    page: int
    page_size: int
    retention_days: int


class InviteOut(AdminUserOut):
    """The new account, and whether the invitation email went out."""

    email_sent: bool
