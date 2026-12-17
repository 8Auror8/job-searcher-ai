"""A failed email (provider outage, quota limit) must never break the request that sent it."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from httpx import AsyncClient

from app.core.config import Settings
from app.services import mailer as mail
from tests.conftest import PASSWORD, FakeMailer, csrf, login, register_and_verify

REAL_CLIENT = httpx.AsyncClient
EMAIL = mail.Email(to="ana@example.com", subject="Hola", text="texto", html="<p>texto</p>")
Handler = Callable[[httpx.Request], httpx.Response]


def use_transport(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> None:
    def client(**kwargs: Any) -> httpx.AsyncClient:
        return REAL_CLIENT(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(mail.httpx, "AsyncClient", client)


async def test_resend_mailer_reports_success(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []

    def ok(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "abc"})

    use_transport(monkeypatch, ok)
    sender = "OneJobHub <no-reply@onejobhub.com>"
    assert await mail.ResendMailer("key", sender).send(EMAIL) is True
    body = json.loads(seen[0].content)
    assert body["from"] == sender
    assert body["to"] == ["ana@example.com"]
    assert seen[0].headers["Authorization"] == "Bearer key"


@pytest.mark.parametrize(
    "handler",
    [
        lambda _: httpx.Response(429, json={"message": "daily quota"}),
        lambda _: httpx.Response(403, json={"message": "domain not verified"}),
        lambda request: (_ for _ in ()).throw(httpx.ConnectError("down", request=request)),
    ],
    ids=["quota", "rejected", "network"],
)
async def test_resend_mailer_never_raises(
    monkeypatch: pytest.MonkeyPatch, handler: Handler
) -> None:
    use_transport(monkeypatch, handler)
    assert await mail.ResendMailer("key", "x@onejobhub.com").send(EMAIL) is False


async def test_sign_up_works_when_the_email_fails(client: AsyncClient, mailer: FakeMailer) -> None:
    mailer.fail = True
    payload = {"email": "ana@example.com", "password": PASSWORD, "accept_terms": True}
    resp = await client.post("/api/auth/register", json=payload)
    assert resp.status_code == 202  # same answer as a successful send

    # Once email works again, asking again sends the link and the account can be used.
    mailer.fail = False
    assert (await client.post("/api/auth/register", json=payload)).status_code == 202
    resp = await client.post("/api/auth/verify-email", json={"token": mailer.last_token()})
    assert resp.status_code == 200
    assert (await login(client)).status_code == 200


async def test_forgot_password_answers_the_same_when_the_email_fails(
    client: AsyncClient, mailer: FakeMailer
) -> None:
    await register_and_verify(client, mailer)
    client.cookies.clear()
    mailer.fail = True
    resp = await client.post("/api/auth/password/forgot", json={"email": "ana@example.com"})
    assert resp.status_code == 202


async def test_admin_is_told_when_the_invitation_email_fails(
    client: AsyncClient, mailer: FakeMailer, settings: Settings
) -> None:
    settings.admin_emails = "admin@example.com"
    await register_and_verify(client, mailer, "admin@example.com")
    client.cookies.clear()
    assert (await login(client, "admin@example.com")).status_code == 200

    mailer.fail = True
    resp = await client.post(
        "/api/admin/users", json={"email": "new@example.com"}, headers=csrf(client)
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["email_sent"] is False
    assert created["pending_invitation"] is True  # the account is kept

    path = f"/api/admin/users/{created['id']}/invitation"
    retry = await client.post(path, headers=csrf(client))
    assert retry.status_code == 502
    assert retry.json()["error"]["code"] == "email_not_sent"

    mailer.fail = False
    assert (await client.post(path, headers=csrf(client))).status_code == 202
    assert "/accept-invitation?token=" in mailer.sent[-1].text
