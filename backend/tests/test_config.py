"""DATABASE_URL must work exactly as the hosting providers show it."""

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings, normalize_database_url

NEON = (
    "postgresql://owner:p%40ss%2Fword@ep-demo-123-pooler.c-2.eu-central-1.aws.neon.tech/neondb"
    "?sslmode=require&channel_binding=require"
)


def test_neon_url_is_adapted_for_asyncpg() -> None:
    settings = Settings(_env_file=None, environment="test", database_url=NEON)
    url = make_url(settings.database_url)
    assert url.drivername == "postgresql+asyncpg"
    assert url.host == "ep-demo-123.c-2.eu-central-1.aws.neon.tech"
    assert url.password == "p@ss/word"  # special characters survive
    assert dict(url.query) == {"ssl": "require"}

    # What actually reaches asyncpg.connect(): no libpq-only options.
    engine = create_async_engine(settings.database_url)
    _, kwargs = engine.dialect.create_connect_args(engine.url)
    assert kwargs["ssl"] == "require"
    assert not {"sslmode", "channel_binding"} & kwargs.keys()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+asyncpg"])
def test_postgres_schemes(scheme: str) -> None:
    assert (
        normalize_database_url(f" {scheme}://u:p@db:5432/app\n")
        == "postgresql+asyncpg://u:p@db:5432/app"
    )


def test_other_hosts_and_sqlite_are_untouched() -> None:
    sqlite = "sqlite+aiosqlite:///./jobpilot.db"
    assert normalize_database_url(sqlite) == sqlite
    other = "postgresql+asyncpg://u:p@my-pooler.example.com/app?ssl=require"
    assert normalize_database_url(other) == other
