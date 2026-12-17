import uuid
from datetime import datetime

from pydantic import BaseModel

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
