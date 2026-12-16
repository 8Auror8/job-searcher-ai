"""API schemas for job offers and matches."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.services.matching.scoring import Explanation


class SourceOut(BaseModel):
    """What the source's terms require us to show next to each offer."""

    name: str
    label: str
    homepage: str
    attribution: str


class MatchSummaryOut(BaseModel):
    id: uuid.UUID
    score: int
    state: str
    explanation: Explanation
    cv_id: uuid.UUID | None
    scored_at: datetime
    title: str
    company: str
    location: str
    remote: str
    url: str
    employment_type: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    posted_at: datetime | None
    closed: bool
    source: SourceOut


class MatchOut(MatchSummaryOut):
    description: str
    tags: list[str]


class MatchPageOut(BaseModel):
    items: list[MatchSummaryOut]
    total: int


class MatchStateIn(BaseModel):
    state: Literal["new", "saved", "dismissed"]


class RunIn(BaseModel):
    consent: bool = False


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    total: int
    scored: int
    failed: int
    failed_sources: list[str]
    error: str | None
    created_at: datetime
    finished_at: datetime | None
