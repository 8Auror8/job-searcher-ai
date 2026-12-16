import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


def production(**values: object) -> Settings:
    return Settings(
        _env_file=None,
        environment="production",
        jwt_secret="x" * 40,
        cookie_secure=True,
        **values,
    )


def client_for(settings: Settings) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(create_app(settings)), base_url="https://test")


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/auth/login"),
        ("POST", "/api/auth/register"),
        ("POST", "/api/auth/refresh"),
        ("POST", "/api/auth/verify-email"),
        ("POST", "/api/auth/password/reset"),
        ("GET", "/api/auth/google/login"),
        ("GET", "/api/users/me"),
        ("GET", "/api/cvs"),
        ("GET", "/api/jobs/matches"),
    ],
)
async def test_production_is_closed_by_default(method: str, path: str) -> None:
    async with client_for(production()) as client:
        client.cookies.set("access_token", "any-existing-session")
        response = await client.request(method, path)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "site_closed"


async def test_site_opens_only_when_asked() -> None:
    assert not Settings(_env_file=None, environment="development").site_closed
    async with client_for(production(public_access=True)) as client:
        assert (await client.get("/api/users/me")).status_code == 401
