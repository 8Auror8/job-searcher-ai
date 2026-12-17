"""Account administration. Every route requires an admin (ADR-0007)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import AdminUser, AuthServiceDep, SessionDep
from app.core.rate_limit import limiter
from app.schemas.admin import (
    AdminStats,
    AdminUserOut,
    AdminUserPage,
    InviteIn,
    InviteOut,
    LogEventPage,
)
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])

ADMIN_WRITE_LIMIT = "30/minute"


def get_admin_service(session: SessionDep, auth: AuthServiceDep) -> AdminService:
    return AdminService(session, auth)


AdminServiceDep = Annotated[AdminService, Depends(get_admin_service)]


@router.get("/stats")
async def stats(_: AdminUser, service: AdminServiceDep) -> AdminStats:
    return await service.stats()


@router.get("/logs")
async def list_logs(
    _: AdminUser,
    service: AdminServiceDep,
    level: Annotated[str, Query(pattern="^(|error|warning|info)$")] = "",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> LogEventPage:
    return await service.logs(level, page, page_size)


@router.get("/users")
async def list_users(
    _: AdminUser,
    service: AdminServiceDep,
    q: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminUserPage:
    return await service.list_users(q, page, page_size)


@router.post("/users", status_code=status.HTTP_201_CREATED)
@limiter.limit(ADMIN_WRITE_LIMIT)
async def invite_user(
    request: Request, admin: AdminUser, body: InviteIn, service: AdminServiceDep
) -> InviteOut:
    return await service.invite(admin, body.email)


@router.post("/users/{user_id}/invitation", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(ADMIN_WRITE_LIMIT)
async def resend_invitation(
    request: Request, admin: AdminUser, user_id: uuid.UUID, service: AdminServiceDep
) -> None:
    await service.resend_invitation(admin, user_id)


@router.post("/users/{user_id}/deactivate")
async def deactivate(
    admin: AdminUser, user_id: uuid.UUID, service: AdminServiceDep
) -> AdminUserOut:
    return await service.set_active(admin, user_id, active=False)


@router.post("/users/{user_id}/activate")
async def activate(admin: AdminUser, user_id: uuid.UUID, service: AdminServiceDep) -> AdminUserOut:
    return await service.set_active(admin, user_id, active=True)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(admin: AdminUser, user_id: uuid.UUID, service: AdminServiceDep) -> None:
    await service.delete(admin, user_id)
