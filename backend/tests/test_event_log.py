"""Warnings, errors and admin actions are kept so admins can read them in the app."""

from datetime import timedelta
from typing import Any

import pytest
import structlog
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import utcnow
from app.core.event_log import flush_events
from app.models import LogEvent
from tests.conftest import FakeMailer, csrf, login, register_and_verify

ADMIN = "admin@example.com"
log = structlog.get_logger()


@pytest.fixture(autouse=True)
def admin_emails(settings: Settings) -> None:
    settings.admin_emails = ADMIN


async def sign_in_as_admin(client: AsyncClient, mailer: FakeMailer) -> None:
    await register_and_verify(client, mailer, ADMIN)
    client.cookies.clear()
    assert (await login(client, ADMIN)).status_code == 200


async def get_logs(client: AsyncClient, **params: Any) -> dict[str, Any]:
    resp = await client.get("/api/admin/logs", params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()  # type: ignore[no-any-return]


async def test_errors_are_kept_without_personal_data(
    client: AsyncClient, mailer: FakeMailer
) -> None:
    await sign_in_as_admin(client, mailer)
    log.error("email_send_failed", status=429, subject="Hola", to="ana@example.com", token="abc")
    log.info("something_routine", detail="not kept")

    page = await get_logs(client)
    assert page["retention_days"] == 30
    assert page["items"][0]["created_at"].endswith(("Z", "+00:00"))
    events = [item["event"] for item in page["items"]]
    assert "email_send_failed" in events
    assert "something_routine" not in events and "request" not in events
    failed = next(i for i in page["items"] if i["event"] == "email_send_failed")
    assert failed["level"] == "error"
    assert failed["details"] == {"status": 429, "subject": "Hola"}  # no address, no token


async def test_exceptions_keep_only_the_error_type(client: AsyncClient, mailer: FakeMailer) -> None:
    await sign_in_as_admin(client, mailer)
    try:
        raise ValueError("secret text that must not be stored")
    except ValueError:
        log.exception("match_run_failed", run_id="r-1")

    item = (await get_logs(client, level="error"))["items"][0]
    assert item["details"] == {"run_id": "r-1", "error": "ValueError"}


async def test_admin_actions_are_an_audit_trail(client: AsyncClient, mailer: FakeMailer) -> None:
    await sign_in_as_admin(client, mailer)
    resp = await client.post(
        "/api/admin/users", json={"email": "new@example.com"}, headers=csrf(client)
    )
    assert resp.status_code == 201
    log.warning("embeddings_unavailable", reason="quota")

    info = (await get_logs(client, level="info"))["items"]
    assert [i["event"] for i in info] == ["admin_action"]
    assert info[0]["details"]["action"] == "invite"
    assert info[0]["details"]["email_sent"] is True
    assert "email" not in info[0]["details"]
    assert [i["event"] for i in (await get_logs(client, level="warning"))["items"]] == [
        "embeddings_unavailable"
    ]
    assert (await client.get("/api/admin/logs", params={"level": "debug"})).status_code == 422


async def test_old_events_are_deleted_and_pages_work(
    client: AsyncClient, mailer: FakeMailer, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory() as s:
        s.add(LogEvent(level="error", event="ancient", created_at=utcnow() - timedelta(days=31)))
        s.add_all(LogEvent(level="warning", event=f"recent_{n}", details={}) for n in range(3))
        await s.commit()
    await sign_in_as_admin(client, mailer)

    page = await get_logs(client, page_size=2)
    events = [i["event"] for i in page["items"]]
    assert "ancient" not in events
    assert page["total"] >= 3 and len(events) == 2
    second = await get_logs(client, page=2, page_size=2)
    assert {i["event"] for i in second["items"]}.isdisjoint(events)


class BrokenSession:
    def add_all(self, _: Any) -> None:
        raise RuntimeError("database down")

    async def rollback(self) -> None:
        return None


async def test_a_storage_failure_never_breaks_the_request() -> None:
    log.error("email_send_failed", status=500)
    await flush_events(BrokenSession())  # type: ignore[arg-type]
    # The failure itself is reported to the console only, never captured again.
    await flush_events(BrokenSession())  # type: ignore[arg-type]
