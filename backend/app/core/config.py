"""Application settings, loaded exclusively from environment variables (or a .env file)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

_DEV_SECRET = "dev-insecure-secret-change-me-0123456789abcdef"  # noqa: S105 - dev-only default


def normalize_database_url(value: str) -> str:
    """Accept the connection string exactly as Neon/Render show it.

    They give `postgresql://...?sslmode=require&channel_binding=require`, but we use the asyncpg
    driver, which takes `ssl` and rejects libpq-only options.
    """
    url = make_url(value.strip())
    if url.drivername not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        return value.strip()
    query = dict(url.query)
    query.pop("channel_binding", None)
    sslmode = query.pop("sslmode", None)
    if sslmode is not None:
        query.setdefault("ssl", sslmode)
    host = url.host
    if host and host.endswith(".neon.tech"):
        # Use the direct endpoint: SQLAlchemy already pools connections, and asyncpg's prepared
        # statements can clash with Neon's transaction-mode pooler.
        host = host.replace("-pooler.", ".", 1)
    url = url.set(drivername="postgresql+asyncpg", host=host, query=query)
    return url.render_as_string(hide_password=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    frontend_url: str = "http://localhost:5173"
    database_url: str = "sqlite+aiosqlite:///./jobpilot.db"
    # A deployed site answers nobody, not even existing sessions, unless this is set to true.
    public_access: bool = False

    # Auth
    jwt_secret: str = Field(default=_DEV_SECRET, min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    verify_email_hours: int = 24
    reset_password_minutes: int = 60
    invite_hours: int = 72
    # Comma-separated emails that get the admin role when they sign in (ADR-0007).
    admin_emails: str = ""
    cookie_secure: bool = False

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:5173/api/auth/google/callback"

    # AI (Sprint 2+). Without ANTHROPIC_API_KEY the app still works: CV profiles are filled by hand.
    anthropic_api_key: str = ""
    ai_model_extraction: str = "claude-haiku-5-5"  # ADR-0001: Haiku for high-volume extraction
    ai_daily_calls_per_user: int = 20

    # Matching. Without VOYAGE_API_KEY offers are preselected by keywords instead (ADR-0006).
    ai_model_matching: str = "claude-haiku-5-5"
    match_top_n: int = Field(default=20, ge=1, le=50)  # offers scored by Claude per search
    match_pool_size: int = Field(default=100, ge=1, le=500)  # best ranked, scored over time
    ai_daily_scores_per_user: int = 60
    voyage_api_key: str = ""
    voyage_model: str = "voyage-4-lite"

    # Job sources (Sprint 3). These two stay off unless switched on, even with a key set:
    # Adzuna's trial has 25 calls in total; Jooble hasn't confirmed our use (docs/legal.md).
    adzuna_enabled: bool = False
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_call_cap: int = Field(default=20, ge=0, le=25)  # keeps 5 calls for the demo
    jooble_enabled: bool = False
    jooble_api_key: str = ""

    # Email
    resend_api_key: str = ""
    email_from: str = "JobPilot AI <onboarding@resend.dev>"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def admin_email_set(self) -> frozenset[str]:
        return frozenset(e.strip().lower() for e in self.admin_emails.split(",") if e.strip())

    @property
    def site_closed(self) -> bool:
        return self.is_production and not self.public_access

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if self.is_production:
            if self.jwt_secret == _DEV_SECRET:
                raise ValueError("JWT_SECRET must be set in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
