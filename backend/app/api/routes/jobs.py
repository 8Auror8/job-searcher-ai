"""Job search runs and scored offers."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status

from app.api.deps import CurrentUser, SessionDep, SettingsDep, get_match_runner
from app.core.rate_limit import limiter
from app.models import Job, JobMatch
from app.schemas.job import (
    MatchOut,
    MatchPageOut,
    MatchStateIn,
    MatchSummaryOut,
    RunIn,
    RunOut,
    SourceOut,
)
from app.services.jobs.sources import SOURCE_INFO
from app.services.matching.scoring import Explanation
from app.services.matching.service import MatchFilters, MatchRunner, MatchService

router = APIRouter(prefix="/jobs", tags=["jobs"])


def get_match_service(
    session: SessionDep, user: CurrentUser, settings: SettingsDep
) -> MatchService:
    return MatchService(session, user, settings)


ServiceDep = Annotated[MatchService, Depends(get_match_service)]


def _summary(match: JobMatch, job: Job) -> MatchSummaryOut:
    info = SOURCE_INFO[job.source]
    return MatchSummaryOut(
        id=match.id,
        score=match.score,
        state=match.state,
        explanation=Explanation.model_validate(match.explanation),
        cv_id=match.cv_id,
        scored_at=match.scored_at,
        title=job.title,
        company=job.company,
        location=job.location,
        remote=job.remote,
        url=job.url,
        employment_type=job.employment_type,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_period=job.salary_period,
        posted_at=job.posted_at,
        closed=job.closed_at is not None,
        source=SourceOut(
            name=info.name, label=info.label, homepage=info.homepage, attribution=info.attribution
        ),
    )


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("10/hour")
async def start_run(
    request: Request,
    body: RunIn,
    service: ServiceDep,
    runner: Annotated[MatchRunner | None, Depends(get_match_runner)],
    background: BackgroundTasks,
) -> RunOut:
    run = await service.start_run(ai_ready=runner is not None, consent=body.consent)
    result = RunOut.model_validate(run)
    if runner is not None:
        background.add_task(runner.execute, run.id)
    return result


@router.get("/runs/latest")
async def latest_run(service: ServiceDep) -> RunOut | None:
    run = await service.latest_run()
    return RunOut.model_validate(run) if run else None


@router.get("/matches")
async def list_matches(
    service: ServiceDep,
    state: Literal["new", "saved", "dismissed"] | None = None,
    min_score: Annotated[int, Query(ge=0, le=100)] = 0,
    source: Annotated[str | None, Query(max_length=30)] = None,
    remote: Literal["remote", "hybrid", "onsite", "unknown"] | None = None,
    posted_within_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MatchPageOut:
    rows, total = await service.list(
        MatchFilters(state, min_score, source, remote, posted_within_days, limit, offset)
    )
    return MatchPageOut(items=[_summary(m, j) for m, j in rows], total=total)


@router.get("/matches/{match_id}")
async def get_match(match_id: uuid.UUID, service: ServiceDep) -> MatchOut:
    match, job = await service.get(match_id)
    return MatchOut(**_summary(match, job).model_dump(), description=job.description, tags=job.tags)


@router.patch("/matches/{match_id}")
async def set_match_state(
    match_id: uuid.UUID, body: MatchStateIn, service: ServiceDep
) -> MatchSummaryOut:
    return _summary(*await service.set_state(match_id, body.state))
