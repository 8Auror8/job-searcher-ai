"""Which sources are active, according to the settings."""

from app.core.config import Settings
from app.services.jobs.base import JobSource
from app.services.jobs.companies import load_companies
from app.services.jobs.http import JobHttp
from app.services.jobs.sources import (
    Adzuna,
    Arbeitnow,
    Greenhouse,
    Himalayas,
    Jobicy,
    Jooble,
    Lever,
    RemoteOk,
)


def build_sources(settings: Settings, http: JobHttp) -> list[JobSource]:
    companies = load_companies()
    sources: list[JobSource] = [
        Greenhouse(http, [c for c in companies if c.platform == "greenhouse"]),
        Lever(http, [c for c in companies if c.platform == "lever"]),
        Jobicy(http),
        Himalayas(http),
        Arbeitnow(http),
        RemoteOk(http),
    ]
    # Having a key is not enough: both need an explicit switch (docs/legal.md).
    if settings.adzuna_enabled and settings.adzuna_app_id and settings.adzuna_app_key:
        sources.append(
            Adzuna(http, settings.adzuna_app_id, settings.adzuna_app_key, settings.adzuna_call_cap)
        )
    if settings.jooble_enabled and settings.jooble_api_key:
        sources.append(Jooble(http, settings.jooble_api_key))
    return sources
