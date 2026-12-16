"""Adapters for the sources approved in docs/legal.md. One class per API."""

from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

import structlog

from app.services.jobs.base import (
    JobPosting,
    JsonDict,
    RemoteMode,
    SalaryPeriod,
    SearchQuery,
    SourceError,
    SourceInfo,
    Target,
)
from app.services.jobs.companies import Company
from app.services.jobs.http import JobHttp
from app.services.jobs.normalize import detect_remote, html_to_text

log = structlog.get_logger()

_PERIODS: dict[str, SalaryPeriod] = {
    "annual": "year",
    "yearly": "year",
    "monthly": "month",
    "weekly": "week",
    "daily": "day",
    "hourly": "hour",
    # Lever
    "per-year-salary": "year",
    "per-month-salary": "month",
    "per-week-salary": "week",
    "per-day-wage": "day",
    "per-hour-wage": "hour",
}
_LEVER_MODES: dict[str, RemoteMode] = {
    "remote": "remote",
    "hybrid": "hybrid",
    "on-site": "onsite",
    "onsite": "onsite",
}


def _items(data: Any, key: str | None = None) -> list[JsonDict]:
    items = data.get(key) if key and isinstance(data, dict) else data
    if not isinstance(items, list):
        raise SourceError("unexpected response format")
    return [i for i in items if isinstance(i, dict)]


def _map(
    source: str, items: list[JsonDict], mapper: Callable[[JsonDict], JobPosting]
) -> list[JobPosting]:
    """Map every item. One malformed offer must not discard the rest."""
    jobs: list[JobPosting] = []
    for item in items:
        try:
            jobs.append(mapper(item))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError):
            continue
    skipped = len(items) - len(jobs)
    if skipped:
        log.warning("job_items_skipped", source=source, skipped=skipped, ok=len(jobs))
    if skipped and not jobs:
        raise SourceError("no valid offers, the response format may have changed")
    return jobs


def _epoch(value: float | None) -> datetime | None:
    return datetime.fromtimestamp(value, UTC) if value else None


def _iso(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)).astimezone(UTC)


def _period(value: Any) -> SalaryPeriod | None:
    return _PERIODS.get(str(value).lower())


def _search_targets(queries: list[SearchQuery]) -> list[Target]:
    unique = dict.fromkeys(" ".join(q.keywords.casefold().split())[:140] for q in queries)
    return [Target(key=k, query=SearchQuery(k)) for k in unique if len(k) >= 2]


def _keywords(target: Target) -> str:
    if target.query is None:
        raise ValueError("this source needs a search query")
    return target.query.keywords


# ── Aggregators without API key ────────────────────────────────────────


class Arbeitnow:
    """Feed without search, newest first, 300 offers per page. Mostly jobs in Germany."""

    info = SourceInfo(
        name="arbeitnow",
        label="Arbeitnow",
        homepage="https://www.arbeitnow.com",
        attribution="Oferta de Arbeitnow",
        min_interval=timedelta(hours=6),
        priority=30,
    )

    def __init__(self, http: JobHttp) -> None:
        self.http = http

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return [Target(key="feed")]

    async def fetch(self, target: Target) -> list[JobPosting]:
        data = await self.http.get("https://www.arbeitnow.com/api/job-board-api")
        return _map(self.info.name, _items(data, "data"), self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        return JobPosting(
            external_id=j["slug"],
            url=j["url"],
            title=j["title"],
            company=j.get("company_name") or "",
            location=j.get("location") or "",
            remote="remote" if j.get("remote") else "unknown",
            description=html_to_text(j.get("description")),
            tags=j.get("tags") or [],
            employment_type=", ".join(j.get("job_types") or []),
            posted_at=_epoch(j.get("created_at")),
        )


class Jobicy:
    """Remote jobs. Its terms allow storing and AI scoring, with credit and a link to Jobicy."""

    info = SourceInfo(
        name="jobicy",
        label="Jobicy",
        homepage="https://jobicy.com",
        attribution="Oferta de Jobicy",
        min_interval=timedelta(hours=6),
        priority=20,
    )

    def __init__(self, http: JobHttp) -> None:
        self.http = http

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return _search_targets(queries)

    async def fetch(self, target: Target) -> list[JobPosting]:
        tag = _keywords(target).replace(",", " ")  # in their syntax a comma means OR
        # geo=spain also returns offers open to Europe, EMEA and anywhere.
        data = await self.http.get(
            "https://jobicy.com/api/jobs", {"count": 100, "geo": "spain", "tag": tag}
        )
        return _map(self.info.name, _items(data, "jobs"), self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        return JobPosting(
            external_id=str(j["id"]),
            url=j["url"],
            title=j["jobTitle"],
            company=j.get("companyName") or "",
            location=j.get("jobGeo") or "",
            remote="remote",
            description=html_to_text(j.get("jobDescription") or j.get("jobExcerpt")),
            tags=j.get("jobIndustry") or [],
            employment_type=", ".join(j.get("jobType") or []),
            salary_min=j.get("salaryMin"),
            salary_max=j.get("salaryMax"),
            salary_currency=j.get("salaryCurrency"),
            salary_period=_period(j.get("salaryPeriod")),
            posted_at=_iso(j.get("pubDate")),
            expires_at=_iso(j.get("expiryDate")),
        )


class Himalayas:
    """Remote jobs open to Spain. The offers may only be shown inside our own app."""

    info = SourceInfo(
        name="himalayas",
        label="Himalayas",
        homepage="https://himalayas.app",
        attribution="Oferta de Himalayas",
        min_interval=timedelta(hours=6),
        priority=21,
    )
    pages = 3  # 20 offers each

    def __init__(self, http: JobHttp) -> None:
        self.http = http

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return _search_targets(queries)

    async def fetch(self, target: Target) -> list[JobPosting]:
        items: list[JsonDict] = []
        for page in range(1, self.pages + 1):
            data = await self.http.get(
                "https://himalayas.app/jobs/api/search",
                {"q": _keywords(target), "country": "ES", "ai_training": "hide", "page": page},
            )
            batch = _items(data, "jobs")
            if not batch:
                break
            items += batch
        return _map(self.info.name, items, self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        countries = j.get("locationRestrictions") or []
        return JobPosting(
            external_id=j["guid"].removeprefix("https://himalayas.app/")[:200],
            url=j["applicationLink"],  # their terms: use it unchanged
            title=j["title"],
            company=j.get("companyName") or "",
            location=", ".join(countries) or "Worldwide",
            countries=countries,
            remote="remote",
            description=html_to_text(j.get("description") or j.get("excerpt")),
            tags=[c.replace("-", " ") for c in j.get("categories") or []],
            employment_type=j.get("employmentType"),
            salary_min=j.get("minSalary"),
            salary_max=j.get("maxSalary"),
            salary_currency=j.get("currency"),
            salary_period=_period(j.get("salaryPeriod")),
            posted_at=_epoch(j.get("pubDate")),
            expires_at=_epoch(j.get("expiryDate")),
        )


class RemoteOk:
    """Feed with the latest ~100 offers. Links must be followable and credit "Remote OK"."""

    info = SourceInfo(
        name="remoteok",
        label="Remote OK",
        homepage="https://remoteok.com",
        attribution="Oferta de Remote OK",
        min_interval=timedelta(hours=6),
        priority=31,
    )

    def __init__(self, http: JobHttp) -> None:
        self.http = http

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return [Target(key="feed")]

    async def fetch(self, target: Target) -> list[JobPosting]:
        # The first element is the legal notice, not an offer.
        items = [i for i in _items(await self.http.get("https://remoteok.com/api")) if "id" in i]
        return _map(self.info.name, items, self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        has_salary = bool(j.get("salary_min") or j.get("salary_max"))
        return JobPosting(
            external_id=str(j["id"]),
            url=j["url"],
            title=j["position"],
            company=j.get("company") or "",
            location=j.get("location") or "",
            remote="remote",
            description=html_to_text(j.get("description")),
            tags=j.get("tags") or [],
            salary_min=j.get("salary_min"),
            salary_max=j.get("salary_max"),
            salary_currency="USD" if has_salary else None,
            salary_period="year" if has_salary else None,
            posted_at=_epoch(j.get("epoch")),
        )


# ── Company boards (ATS) ───────────────────────────────────────────────


class _CompanyBoards:
    def __init__(self, http: JobHttp, companies: Iterable[Company]) -> None:
        self.http = http
        self.companies = list(companies)

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return [Target(key=c.slug, board=c.slug, company=c.name) for c in self.companies]


class Greenhouse(_CompanyBoards):
    info = SourceInfo(
        name="greenhouse",
        label="Greenhouse",
        homepage="https://www.greenhouse.com",
        attribution="Oferta de la web de la empresa",
        min_interval=timedelta(hours=12),
        priority=10,
    )

    async def fetch(self, target: Target) -> list[JobPosting]:
        data = await self.http.get(
            f"https://boards-api.greenhouse.io/v1/boards/{target.board}/jobs", {"content": "true"}
        )
        return _map(self.info.name, _items(data, "jobs"), lambda j: self._job(j, target))

    @staticmethod
    def _job(j: JsonDict, target: Target) -> JobPosting:
        location = (j.get("location") or {}).get("name") or ""
        return JobPosting(
            external_id=str(j["id"]),
            url=j["absolute_url"],
            title=j["title"],
            company=target.company or "",
            location=location,
            remote=detect_remote(location),
            description=html_to_text(j.get("content"), escaped=True),
            tags=[d["name"] for d in j.get("departments") or [] if d.get("name")],
            posted_at=_iso(j.get("first_published") or j.get("updated_at")),
            expires_at=_iso(j.get("application_deadline")),
        )


class Lever(_CompanyBoards):
    info = SourceInfo(
        name="lever",
        label="Lever",
        homepage="https://www.lever.co",
        attribution="Oferta de la web de la empresa",
        min_interval=timedelta(hours=12),
        priority=11,
    )

    async def fetch(self, target: Target) -> list[JobPosting]:
        data = await self.http.get(
            f"https://api.lever.co/v0/postings/{target.board}", {"mode": "json"}
        )
        return _map(self.info.name, _items(data), lambda j: self._job(j, target))

    @staticmethod
    def _job(j: JsonDict, target: Target) -> JobPosting:
        categories = j.get("categories") or {}
        location = "; ".join(categories.get("allLocations") or [categories.get("location") or ""])
        sections = [j.get("descriptionPlain") or ""]
        for block in j.get("lists") or []:
            sections.append(f"{block.get('text', '')}\n{html_to_text(block.get('content'))}")
        sections.append(j.get("additionalPlain") or "")
        salary = j.get("salaryRange") or {}
        return JobPosting(
            external_id=j["id"],
            url=j["hostedUrl"],
            title=j["text"],
            company=target.company or "",
            location=location,
            countries=["Spain"] if j.get("country") == "ES" else [],
            remote=_LEVER_MODES.get(j.get("workplaceType") or "", detect_remote(location)),
            description="\n\n".join(s.strip() for s in sections if s.strip()),
            tags=[t for t in (categories.get("department"), categories.get("team")) if t],
            employment_type=categories.get("commitment"),
            salary_min=salary.get("min"),
            salary_max=salary.get("max"),
            salary_currency=salary.get("currency"),
            salary_period=_period(salary.get("interval")),
            posted_at=_epoch(j["createdAt"] / 1000 if j.get("createdAt") else None),
        )


# ── Sources with API key, disabled by default ──────────────────────────


class Adzuna:
    """Trial plan: 25 calls in total (docs/legal.md 2.4), so every call is counted and cached."""

    info = SourceInfo(
        name="adzuna",
        label="Adzuna",
        homepage="https://www.adzuna.es",
        attribution="Jobs by Adzuna",
        min_interval=timedelta(days=30),
        priority=40,
        call_cap=20,
        scheduled=False,
    )

    def __init__(self, http: JobHttp, app_id: str, app_key: str, call_cap: int) -> None:
        self.http = http
        self._auth = {"app_id": app_id, "app_key": app_key}
        self.info = replace(Adzuna.info, call_cap=call_cap)

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return _search_targets(queries)

    async def fetch(self, target: Target) -> list[JobPosting]:
        data = await self.http.get(
            "https://api.adzuna.com/v1/api/jobs/es/search/1",
            {**self._auth, "what": _keywords(target), "results_per_page": 50},
            retry=False,  # a retry would spend another trial call
        )
        return _map(self.info.name, _items(data, "results"), self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        location = (j.get("location") or {}).get("display_name") or ""
        category = (j.get("category") or {}).get("label")
        # Adzuna's own salary estimates are not what the company offers: leave them out.
        estimated = str(j.get("salary_is_predicted")) == "1"
        low = None if estimated else j.get("salary_min")
        high = None if estimated else j.get("salary_max")
        return JobPosting(
            external_id=str(j["id"]),
            url=j["redirect_url"],
            title=html_to_text(j["title"]),
            company=(j.get("company") or {}).get("display_name") or "",
            location=location,
            countries=["Spain"],
            remote=detect_remote(f"{j['title']} {location}"),
            description=html_to_text(j.get("description")),
            tags=[category] if category else [],
            employment_type=j.get("contract_time"),
            salary_min=low,
            salary_max=high,
            salary_currency="EUR" if low or high else None,
            salary_period="year" if low or high else None,
            posted_at=_iso(j.get("created")),
        )


class Jooble:
    """Built but disabled until Jooble confirms our use in writing (docs/legal.md 2.1)."""

    info = SourceInfo(
        name="jooble",
        label="Jooble",
        homepage="https://es.jooble.org",
        attribution="Oferta de Jooble",
        min_interval=timedelta(hours=24),
        priority=41,
        scheduled=False,
    )

    def __init__(self, http: JobHttp, api_key: str) -> None:
        self.http = http
        # The key is part of the path: never log this URL.
        self._url = f"https://es.jooble.org/api/{quote(api_key, safe='')}"

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        return _search_targets(queries)

    async def fetch(self, target: Target) -> list[JobPosting]:
        data = await self.http.post(self._url, {"keywords": _keywords(target)}, retry=False)
        return _map(self.info.name, _items(data, "jobs"), self._job)

    @staticmethod
    def _job(j: JsonDict) -> JobPosting:
        location = j.get("location") or ""
        return JobPosting(
            external_id=str(j["id"]),
            url=j["link"],
            title=html_to_text(j["title"]),
            company=j.get("company") or "",
            location=location,
            countries=["Spain"],
            remote=detect_remote(f"{j['title']} {location}"),
            description=html_to_text(j.get("snippet")),
            employment_type=j.get("type"),
            posted_at=_iso(j.get("updated")),
        )


# Includes disabled sources: their stored offers still need attribution.
SOURCE_INFO: dict[str, SourceInfo] = {
    cls.info.name: cls.info
    for cls in (Greenhouse, Lever, Jobicy, Himalayas, Arbeitnow, RemoteOk, Adzuna, Jooble)
}
