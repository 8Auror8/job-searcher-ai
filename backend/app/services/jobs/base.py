"""Common contract for every job source (HU-301).

A source turns the search queries into `Target`s (one fetch each) and maps each response to
`JobPosting`s. Caching, quotas, filtering, deduplication and storage live in `ingest.py`, so an
adapter only knows about one API.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, field_validator

from app.services.jobs.normalize import clean_text

RemoteMode = Literal["remote", "hybrid", "onsite", "unknown"]
SalaryPeriod = Literal["year", "month", "week", "day", "hour"]
JsonDict = dict[str, Any]

MAX_DESCRIPTION_CHARS = 20_000


class SourceError(Exception):
    """The source could not be read. The message never contains URLs (they may carry API keys)."""


class JobPosting(BaseModel):
    """A job offer in our own format. All text is untrusted third-party data."""

    external_id: str = Field(min_length=1, max_length=200)
    url: str = Field(max_length=2000)
    title: str = Field(min_length=1)
    company: str = ""
    location: str = ""
    countries: list[str] = Field(default_factory=list)
    remote: RemoteMode = "unknown"
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    employment_type: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: SalaryPeriod | None = None
    posted_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("url")
    @classmethod
    def _https_only(cls, value: str) -> str:
        # The URL ends up in a link: never accept javascript:, data: or plain http.
        if not value.lower().startswith("https://"):
            raise ValueError("job URL must use https")
        return value

    @field_validator("title", "company", "location")
    @classmethod
    def _short_text(cls, value: str) -> str:
        return clean_text(value)[:300]

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str) -> str:
        # PostgreSQL rejects NUL characters in text columns.
        return value.replace("\x00", "")[:MAX_DESCRIPTION_CHARS]

    @field_validator("tags")
    @classmethod
    def _limit_tags(cls, value: list[str]) -> list[str]:
        return [tag for t in value if (tag := clean_text(t)[:60])][:30]

    @field_validator("employment_type")
    @classmethod
    def _limit_type(cls, value: str | None) -> str | None:
        return (clean_text(value)[:60] or None) if value else None

    @field_validator("salary_min", "salary_max")
    @classmethod
    def _zero_is_unknown(cls, value: float | None) -> float | None:
        return value if value and value > 0 else None

    @field_validator("salary_currency")
    @classmethod
    def _currency_code(cls, value: str | None) -> str | None:
        return value.upper() if value and len(value) == 3 else None


@dataclass(frozen=True)
class SearchQuery:
    keywords: str


@dataclass(frozen=True)
class Target:
    """One fetch. `key` identifies it for caching; `board` is set for company boards."""

    key: str
    query: SearchQuery | None = None
    board: str | None = None
    company: str | None = None


@dataclass(frozen=True)
class SourceInfo:
    """Facts about a source, including the attribution its terms require (docs/legal.md)."""

    name: str
    label: str
    homepage: str
    attribution: str  # shown to the user, hence in Spanish
    min_interval: timedelta  # the same target is never fetched more often than this
    priority: int  # on duplicates, the lowest number is the one shown
    call_cap: int | None = None  # total calls allowed, ever (persistent counter)
    scheduled: bool = True  # False: only for searches started by a person, never by alerts


class JobSource(Protocol):
    info: SourceInfo

    def targets(self, queries: list[SearchQuery]) -> list[Target]: ...

    async def fetch(self, target: Target) -> list[JobPosting]: ...
