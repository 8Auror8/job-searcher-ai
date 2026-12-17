"""Account administration (ADR-0007).

Admins manage accounts, not their content: they never read CVs, preferences or job matches.
Every change is logged with the admin's id and the target's id, never the target's email.
"""

import uuid
from datetime import timedelta

import structlog
from sqlalchemy import Table, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.db import utcnow
from app.core.errors import AdminProtected, EmailNotSent, EmailTaken, NotFound
from app.core.event_log import RETENTION_DAYS, flush_events, purge_old_events
from app.models import Base, CvVersion, LogEvent, User, UserRole
from app.repositories.users import TokenRepository, UserRepository
from app.schemas.admin import (
    AdminStats,
    AdminUserOut,
    AdminUserPage,
    InviteOut,
    LogEventOut,
    LogEventPage,
)
from app.services.auth_service import AuthService

log = structlog.get_logger()


def _pending_invitation() -> ColumnElement[bool]:
    return User.password_hash.is_(None) & User.google_sub.is_(None)


def _user_tables() -> list[Table]:
    """Tables with a foreign key to users, children first.

    Deleting them explicitly gives the same result on PostgreSQL (which would cascade anyway) and
    on SQLite, where foreign keys are not enforced by default.
    """
    return [
        table
        for table in reversed(Base.metadata.sorted_tables)
        if table.name != "users"
        and any(fk.column.table.name == "users" for fk in table.foreign_keys)
    ]


class AdminService:
    def __init__(self, session: AsyncSession, auth: AuthService) -> None:
        self.session = session
        self.auth = auth
        self.users = UserRepository(session)
        self.tokens = TokenRepository(session)

    async def sync_roles(self) -> None:
        """Make every stored role match ADMIN_EMAILS now, not at each person's next sign-in.

        Without this, removing an email from the setting would leave the account listed (and
        protected) as an admin until that person signed in again.
        """
        admins = self.auth.settings.admin_email_set
        await self.session.execute(
            update(User)
            .where(User.email.in_(admins), User.role != UserRole.ADMIN)
            .values(role=UserRole.ADMIN)
        )
        await self.session.execute(
            update(User)
            .where(User.email.not_in(admins), User.role != UserRole.USER)
            .values(role=UserRole.USER)
        )
        await self.session.commit()

    async def stats(self) -> AdminStats:
        await self.sync_roles()
        since = utcnow() - timedelta(days=30)
        row = (
            await self.session.execute(
                select(
                    func.count(),
                    func.count().filter(User.is_verified.is_(True)),
                    func.count().filter(User.last_login_at >= since),
                    func.count().filter(User.is_active.is_(False)),
                    func.count().filter(_pending_invitation()),
                    func.count().filter(User.role == UserRole.ADMIN),
                ).select_from(User)
            )
        ).one()
        return AdminStats(
            total=row[0],
            verified=row[1],
            active_last_30_days=row[2],
            deactivated=row[3],
            pending_invitations=row[4],
            admins=row[5],
        )

    async def list_users(self, query: str, page: int, page_size: int) -> AdminUserPage:
        await self.sync_roles()
        cv_count = (
            select(func.count(CvVersion.id))
            .where(CvVersion.user_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        conditions = []
        if query.strip():
            pattern = f"%{query.strip().lower().replace('%', '').replace('_', '')}%"
            conditions.append(User.email.like(pattern))
        total = (
            await self.session.execute(select(func.count()).select_from(User).where(*conditions))
        ).scalar_one()
        rows = (
            await self.session.execute(
                select(User, cv_count)
                .where(*conditions)
                .order_by(User.created_at.desc(), User.email)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return AdminUserPage(
            items=[self._out(user, count) for user, count in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def logs(self, level: str, page: int, page_size: int) -> LogEventPage:
        """Newest first. Events older than the retention period are deleted here."""
        await flush_events(self.session)
        await purge_old_events(self.session)
        await self.session.commit()
        conditions = [LogEvent.level == level] if level else []
        total = (
            await self.session.execute(
                select(func.count()).select_from(LogEvent).where(*conditions)
            )
        ).scalar_one()
        rows = (
            await self.session.scalars(
                select(LogEvent)
                .where(*conditions)
                .order_by(LogEvent.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return LogEventPage(
            items=[LogEventOut.model_validate(row, from_attributes=True) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            retention_days=RETENTION_DAYS,
        )

    async def invite(self, admin: User, email: str) -> InviteOut:
        if await self.users.get_by_email(email) is not None:
            raise EmailTaken()
        user = User(email=email)
        self.users.add(user)
        await self.session.flush()
        # The account is kept even if the email fails: the admin can resend it later.
        sent = await self.auth.send_invitation(user)
        await self.session.commit()
        log.info(
            "admin_action",
            action="invite",
            admin_id=str(admin.id),
            target_id=str(user.id),
            email_sent=sent,
        )
        return InviteOut(**self._out(user, 0).model_dump(), email_sent=sent)

    async def resend_invitation(self, admin: User, user_id: uuid.UUID) -> None:
        user = await self._target(admin, user_id)
        if user.password_hash is not None or user.google_sub is not None:
            raise NotFound("This account has no pending invitation.")
        sent = await self.auth.send_invitation(user)
        await self.session.commit()
        log.info(
            "admin_action",
            action="reinvite",
            admin_id=str(admin.id),
            target_id=str(user.id),
            email_sent=sent,
        )
        if not sent:
            raise EmailNotSent()

    async def set_active(self, admin: User, user_id: uuid.UUID, active: bool) -> AdminUserOut:
        user = await self._target(admin, user_id)
        user.is_active = active
        if not active:
            # Ends open sessions now; each request also checks is_active (AuthService).
            await self.tokens.revoke_all_for_user(user.id, utcnow())
        await self.session.commit()
        log.info(
            "admin_action",
            action="activate" if active else "deactivate",
            admin_id=str(admin.id),
            target_id=str(user.id),
        )
        return await self._get_out(user)

    async def delete(self, admin: User, user_id: uuid.UUID) -> None:
        user = await self._target(admin, user_id)
        for table in _user_tables():
            columns = [fk.parent for fk in table.foreign_keys if fk.column.table.name == "users"]
            await self.session.execute(delete(table).where(or_(*(c == user.id for c in columns))))
        await self.session.execute(delete(User).where(User.id == user.id))
        await self.session.commit()
        log.info("admin_action", action="delete", admin_id=str(admin.id), target_id=str(user_id))

    async def _target(self, admin: User, user_id: uuid.UUID) -> User:
        await self.sync_roles()
        user = await self.users.get(user_id)
        if user is None:
            raise NotFound("User not found.")
        await self.session.refresh(user)
        if user.id == admin.id or user.role == UserRole.ADMIN:
            raise AdminProtected()
        return user

    async def _get_out(self, user: User) -> AdminUserOut:
        count = (
            await self.session.execute(
                select(func.count(CvVersion.id)).where(CvVersion.user_id == user.id)
            )
        ).scalar_one()
        return self._out(user, count)

    @staticmethod
    def _out(user: User, cv_count: int) -> AdminUserOut:
        return AdminUserOut(
            id=user.id,
            email=user.email,
            role=user.role,
            is_verified=user.is_verified,
            is_active=user.is_active,
            pending_invitation=user.password_hash is None and user.google_sub is None,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
            cv_count=cv_count,
        )
