"""Roles and account administration (ADR-0007)."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import Consent, CvVersion, OneTimeToken, RefreshToken, User
from tests.conftest import PASSWORD, FakeMailer, csrf, login, register_and_verify

ADMIN = "admin@example.com"
Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture(autouse=True)
def admin_emails(settings: Settings) -> None:
    settings.admin_emails = f" {ADMIN.upper()} , other-admin@example.com"


async def fresh_login(client: AsyncClient, email: str):  # type: ignore[no-untyped-def]
    """Sign in as someone else, as from a new browser."""
    client.cookies.clear()
    return await login(client, email)


async def sign_in(client: AsyncClient, email: str) -> None:
    resp = await fresh_login(client, email)
    assert resp.status_code == 200, resp.text


async def setup_accounts(client: AsyncClient, mailer: FakeMailer) -> dict[str, str]:
    """An admin and a normal user; returns the user's id. Ends signed in as the admin."""
    await register_and_verify(client, mailer, ADMIN)
    await register_and_verify(client, mailer, "ana@example.com")
    await sign_in(client, "ana@example.com")
    ana_id = (await client.get("/api/users/me")).json()["id"]
    await sign_in(client, ADMIN)
    return {"ana": ana_id}


async def count(sessions: Sessions, model: Any, **where: Any) -> int:
    async with sessions() as s:
        stmt = select(func.count()).select_from(model).filter_by(**where)
        return (await s.execute(stmt)).scalar_one()


async def test_role_follows_admin_emails(client: AsyncClient, mailer: FakeMailer) -> None:
    await setup_accounts(client, mailer)
    assert (await client.get("/api/users/me")).json()["role"] == "admin"
    await sign_in(client, "ana@example.com")
    assert (await client.get("/api/users/me")).json()["role"] == "user"


ADMIN_ROUTES = [
    ("GET", "/api/admin/stats"),
    ("GET", "/api/admin/logs"),
    ("GET", "/api/admin/users"),
    ("POST", "/api/admin/users"),
    ("POST", "/api/admin/users/00000000-0000-0000-0000-000000000000/invitation"),
    ("POST", "/api/admin/users/00000000-0000-0000-0000-000000000000/deactivate"),
    ("POST", "/api/admin/users/00000000-0000-0000-0000-000000000000/activate"),
    ("DELETE", "/api/admin/users/00000000-0000-0000-0000-000000000000"),
]


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
async def test_admin_routes_need_an_admin(
    client: AsyncClient, mailer: FakeMailer, method: str, path: str
) -> None:
    body = {"email": "new@example.com"} if path.endswith("/users") and method == "POST" else None
    assert (await client.request(method, path, json=body)).status_code == 401

    await register_and_verify(client, mailer, "ana@example.com")
    await sign_in(client, "ana@example.com")
    resp = await client.request(method, path, json=body, headers=csrf(client))
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


async def test_removing_an_email_from_the_setting_revokes_admin_at_once(
    client: AsyncClient, mailer: FakeMailer, settings: Settings
) -> None:
    await setup_accounts(client, mailer)
    assert (await client.get("/api/admin/stats")).status_code == 200
    settings.admin_emails = ""
    assert (await client.get("/api/admin/stats")).status_code == 403


async def test_stats_and_list_never_expose_cv_content(
    client: AsyncClient, mailer: FakeMailer
) -> None:
    await setup_accounts(client, mailer)
    stats = (await client.get("/api/admin/stats")).json()
    assert stats == {
        "total": 2,
        "verified": 2,
        "active_last_30_days": 2,
        "deactivated": 0,
        "pending_invitations": 0,
        "admins": 1,
    }
    page = (await client.get("/api/admin/users", params={"q": "ANA", "page_size": 5})).json()
    assert page["total"] == 1
    assert set(page["items"][0]) == {
        "id",
        "email",
        "role",
        "is_verified",
        "is_active",
        "pending_invitation",
        "created_at",
        "last_login_at",
        "cv_count",
    }


async def test_invitation_sets_the_first_password(client: AsyncClient, mailer: FakeMailer) -> None:
    await setup_accounts(client, mailer)
    resp = await client.post(
        "/api/admin/users", json={"email": " New@Example.com "}, headers=csrf(client)
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["email"] == "new@example.com"
    assert created["pending_invitation"] is True
    assert "/accept-invitation?token=" in mailer.sent[-1].text

    again = await client.post(
        "/api/admin/users", json={"email": "new@example.com"}, headers=csrf(client)
    )
    assert again.status_code == 409

    # Before accepting, the invited account cannot sign in.
    assert (await fresh_login(client, "new@example.com")).status_code == 401
    token = mailer.last_token()
    resp = await client.post(
        "/api/auth/invitation/accept", json={"token": token, "password": PASSWORD}
    )
    assert resp.status_code == 200
    await sign_in(client, "new@example.com")
    me = (await client.get("/api/users/me")).json()
    assert me["is_verified"] is True
    assert me["role"] == "user"
    # Single use, and not valid as a password reset token.
    client.cookies.clear()
    reuse = await client.post(
        "/api/auth/invitation/accept", json={"token": token, "password": PASSWORD}
    )
    assert reuse.status_code == 400
    reset = await client.post(
        "/api/auth/password/reset", json={"token": token, "password": PASSWORD}
    )
    assert reset.status_code == 400


async def test_resend_invitation_only_while_pending(
    client: AsyncClient, mailer: FakeMailer
) -> None:
    ids = await setup_accounts(client, mailer)
    new = (
        await client.post(
            "/api/admin/users", json={"email": "new@example.com"}, headers=csrf(client)
        )
    ).json()
    sent = len(mailer.sent)
    resp = await client.post(f"/api/admin/users/{new['id']}/invitation", headers=csrf(client))
    assert resp.status_code == 202
    assert len(mailer.sent) == sent + 1
    resp = await client.post(f"/api/admin/users/{ids['ana']}/invitation", headers=csrf(client))
    assert resp.status_code == 404


async def test_deactivate_ends_sessions_and_activate_restores_access(
    client: AsyncClient, mailer: FakeMailer, session_factory: Sessions
) -> None:
    ids = await setup_accounts(client, mailer)
    resp = await client.post(f"/api/admin/users/{ids['ana']}/deactivate", headers=csrf(client))
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False
    assert await count(session_factory, RefreshToken, revoked_at=None) == 1  # only the admin's
    assert (await fresh_login(client, "ana@example.com")).status_code == 401

    await sign_in(client, ADMIN)
    resp = await client.post(f"/api/admin/users/{ids['ana']}/activate", headers=csrf(client))
    assert resp.json()["is_active"] is True
    await sign_in(client, "ana@example.com")


async def test_deactivated_user_loses_access_immediately(
    client: AsyncClient, mailer: FakeMailer
) -> None:
    await register_and_verify(client, mailer, ADMIN)
    await register_and_verify(client, mailer, "ana@example.com")
    await sign_in(client, "ana@example.com")
    ana_cookies = dict(client.cookies)
    ana_id = (await client.get("/api/users/me")).json()["id"]
    await sign_in(client, ADMIN)
    await client.post(f"/api/admin/users/{ana_id}/deactivate", headers=csrf(client))

    client.cookies.clear()
    client.cookies.update(ana_cookies)
    assert (await client.get("/api/users/me")).status_code == 401
    assert (await client.post("/api/auth/refresh", headers=csrf(client))).status_code == 401


async def test_delete_removes_every_user_record(
    client: AsyncClient, mailer: FakeMailer, session_factory: Sessions
) -> None:
    ids = await setup_accounts(client, mailer)
    await sign_in(client, "ana@example.com")
    resp = await client.post("/api/cvs/blank", json={"name": "Mi CV"}, headers=csrf(client))
    assert resp.status_code == 201
    await sign_in(client, ADMIN)
    page = (await client.get("/api/admin/users", params={"q": "ana"})).json()
    assert page["items"][0]["cv_count"] == 1

    resp = await client.delete(f"/api/admin/users/{ids['ana']}", headers=csrf(client))
    assert resp.status_code == 204
    for model in (CvVersion, RefreshToken, OneTimeToken, Consent):
        assert await count(session_factory, model, user_id=uuid.UUID(ids["ana"])) == 0
    assert await count(session_factory, User) == 1
    assert (await fresh_login(client, "ana@example.com")).status_code == 401
    await sign_in(client, ADMIN)
    missing = await client.delete(f"/api/admin/users/{ids['ana']}", headers=csrf(client))
    assert missing.status_code == 404


async def test_admins_and_self_are_protected(client: AsyncClient, mailer: FakeMailer) -> None:
    await register_and_verify(client, mailer, "other-admin@example.com")
    await setup_accounts(client, mailer)
    me = (await client.get("/api/users/me")).json()["id"]
    page = (await client.get("/api/admin/users", params={"q": "other-admin"})).json()
    other = page["items"][0]["id"]  # never signed in, so still "user" in the database
    for target in (me, other):
        for method, suffix in (("POST", "/deactivate"), ("DELETE", "")):
            resp = await client.request(
                method, f"/api/admin/users/{target}{suffix}", headers=csrf(client)
            )
            assert resp.status_code == 403
            assert resp.json()["error"]["code"] == "admin_protected"


async def test_removed_admin_can_be_managed_without_signing_in_again(
    client: AsyncClient, mailer: FakeMailer, settings: Settings
) -> None:
    """The case from ADR-0007: take the email out of ADMIN_EMAILS, then delete the account."""
    await register_and_verify(client, mailer, "other-admin@example.com")
    await sign_in(client, "other-admin@example.com")  # stored as admin from now on
    client.cookies.clear()
    await setup_accounts(client, mailer)
    page = (await client.get("/api/admin/users", params={"q": "other-admin"})).json()
    other = page["items"][0]
    assert other["role"] == "admin"
    blocked = await client.delete(f"/api/admin/users/{other['id']}", headers=csrf(client))
    assert blocked.status_code == 403

    settings.admin_emails = ADMIN  # removed in Render; the other admin has not signed in since
    page = (await client.get("/api/admin/users", params={"q": "other-admin"})).json()
    assert page["items"][0]["role"] == "user"
    assert (await client.get("/api/admin/stats")).json()["admins"] == 1
    resp = await client.delete(f"/api/admin/users/{other['id']}", headers=csrf(client))
    assert resp.status_code == 204


async def test_new_admin_email_is_listed_as_admin_at_once(
    client: AsyncClient, mailer: FakeMailer, settings: Settings
) -> None:
    ids = await setup_accounts(client, mailer)
    settings.admin_emails = f"{ADMIN},ana@example.com"
    resp = await client.post(f"/api/admin/users/{ids['ana']}/deactivate", headers=csrf(client))
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "admin_protected"
