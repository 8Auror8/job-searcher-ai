"""Matching use cases: start a run, execute it in the background and read the results.

A run goes through `searching` (read the sources), `ranking` (preselection) and `scoring` (Claude).
It lives in the `match_runs` table so the UI can show progress (RNF-04).
"""

import asyncio
import math
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

import structlog
from pgvector.sqlalchemy import Vector
from sqlalchemy import ColumnElement, and_, func, or_, select, type_coerce
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import as_utc, utcnow
from app.core.errors import AppError
from app.models import (
    EMBEDDING_DIMENSIONS,
    AiUsage,
    CvVersion,
    Job,
    JobEmbedding,
    JobMatch,
    MatchRun,
    MatchState,
    Preferences,
    RunStatus,
    User,
)
from app.schemas.cv import CvProfile, PreferencesData
from app.services.consents import ensure_cv_consent
from app.services.jobs.base import JobSource, SearchQuery
from app.services.jobs.ingest import JobIngestService
from app.services.matching.embeddings import Embedder, EmbeddingError
from app.services.matching.scoring import (
    PROMPT_VERSION,
    JobScorer,
    ScoreResult,
    ScoringError,
)
from app.services.matching.texts import (
    KeywordRanker,
    candidate_for_embedding,
    candidate_for_scoring,
    job_for_embedding,
    job_for_scoring,
    search_roles,
    text_hash,
)

log = structlog.get_logger()

FEATURE = "job_match"
ACTIVE = (RunStatus.SEARCHING, RunStatus.RANKING, RunStatus.SCORING)
# A run that takes longer died with the server (for example, on a new deployment).
RUN_TIMEOUT = timedelta(minutes=15)
EMBED_BATCH = 100
MAX_EMBEDDED_PER_RUN = 1000
SCORING_CONCURRENCY = 5

# Two searches at once would insert the same offers twice. One server instance, one lock.
_ingest_lock = asyncio.Lock()


class MatchNotFound(AppError):
    status_code, code, message = 404, "match_not_found", "Offer not found."


class RunInProgress(AppError):
    status_code, code, message = 409, "run_in_progress", "A search is already running."


class NoCv(AppError):
    status_code, code, message = 409, "no_cv", "Upload or create a CV first."


class NoRoles(AppError):
    status_code, code = 409, "no_roles"
    message = "Add the job titles you are looking for to your preferences."


class MatchingUnavailable(AppError):
    status_code, code, message = 503, "ai_unavailable", "AI is not configured on this server."


class ScoreQuotaExceeded(AppError):
    status_code, code, message = 429, "score_quota_exceeded", "Daily scoring limit reached."


@dataclass(frozen=True)
class Candidate:
    """One CV version, ready to be compared with offers."""

    cv_id: uuid.UUID
    text: str  # what Claude sees
    hash: str
    embedding_text: str  # what Voyage sees
    ranker: KeywordRanker


@dataclass(frozen=True)
class Ranked:
    job_id: uuid.UUID
    candidate: Candidate  # the CV version that fits this offer best (RF-24)
    similarity: float


async def calls_today(session: AsyncSession, user_id: uuid.UUID) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(AiUsage)
        .where(
            AiUsage.user_id == user_id,
            AiUsage.feature == FEATURE,
            AiUsage.created_at >= utcnow() - timedelta(days=1),
        )
    )
    return int(count or 0)


# ── Requests (short, inside the HTTP request) ──────────────────────────


@dataclass(frozen=True)
class MatchFilters:
    state: str | None = None
    min_score: int = 0
    source: str | None = None
    remote: str | None = None
    posted_within_days: int | None = None
    limit: int = 20
    offset: int = 0


class MatchService:
    """Every query is scoped to the owner (A01 access control)."""

    def __init__(self, session: AsyncSession, user: User, settings: Settings) -> None:
        self.session = session
        self.user = user
        self.settings = settings

    async def start_run(self, *, ai_ready: bool, consent: bool) -> MatchRun:
        if not ai_ready:
            raise MatchingUnavailable()
        # Serialises two simultaneous clicks of the same user (PostgreSQL; no-op on SQLite).
        await self.session.execute(select(User.id).where(User.id == self.user.id).with_for_update())
        latest = await self.latest_run()
        if latest and latest.status in ACTIVE:
            raise RunInProgress()
        candidates, roles = await load_candidates(self.session, self.user.id)
        if not candidates:
            raise NoCv()
        if not roles:
            raise NoRoles()
        await ensure_cv_consent(self.session, self.user.id, consent)
        used = await calls_today(self.session, self.user.id)
        if used >= self.settings.ai_daily_scores_per_user:
            raise ScoreQuotaExceeded()
        run = MatchRun(user_id=self.user.id, status=RunStatus.SEARCHING)
        self.session.add(run)
        await self.session.commit()
        return run

    async def latest_run(self) -> MatchRun | None:
        run = await self.session.scalar(
            select(MatchRun)
            .where(MatchRun.user_id == self.user.id)
            .order_by(MatchRun.created_at.desc())
            .limit(1)
        )
        if run and run.status in ACTIVE and as_utc(run.created_at) < utcnow() - RUN_TIMEOUT:
            run.status, run.error, run.finished_at = RunStatus.FAILED, "interrupted", utcnow()
            await self.session.commit()
        return run

    async def list(self, filters: MatchFilters) -> tuple[list[tuple[JobMatch, Job]], int]:
        where: list[ColumnElement[bool]] = [
            JobMatch.user_id == self.user.id,
            JobMatch.score >= filters.min_score,
        ]
        if filters.state:
            where.append(JobMatch.state == filters.state)
        else:
            where.append(JobMatch.state != MatchState.DISMISSED)
        if filters.state != MatchState.SAVED:
            # A saved offer stays visible after it closes, marked as closed.
            where += [Job.closed_at.is_(None), Job.duplicate_of_id.is_(None)]
        if filters.source:
            where.append(Job.source == filters.source)
        if filters.remote:
            where.append(Job.remote == filters.remote)
        if filters.posted_within_days:
            where.append(Job.posted_at >= utcnow() - timedelta(days=filters.posted_within_days))
        base = select(JobMatch, Job).join(Job, Job.id == JobMatch.job_id).where(*where)
        total = await self.session.scalar(select(func.count()).select_from(base.subquery()))
        rows = await self.session.execute(
            base.order_by(JobMatch.score.desc(), JobMatch.similarity.desc(), JobMatch.id)
            .limit(filters.limit)
            .offset(filters.offset)
        )
        return [(match, job) for match, job in rows], int(total or 0)

    async def get(self, match_id: uuid.UUID) -> tuple[JobMatch, Job]:
        row = (
            await self.session.execute(
                select(JobMatch, Job)
                .join(Job, Job.id == JobMatch.job_id)
                .where(JobMatch.id == match_id, JobMatch.user_id == self.user.id)
            )
        ).one_or_none()
        if row is None:
            raise MatchNotFound()  # same answer for "missing" and "someone else's"
        return row[0], row[1]

    async def set_state(self, match_id: uuid.UUID, state: str) -> tuple[JobMatch, Job]:
        match, job = await self.get(match_id)
        match.state = state
        await self.session.commit()
        return match, job


async def load_candidates(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[list[Candidate], list[str]]:
    """Active CV versions with content, the primary one first, and the job titles to search."""
    stored = await session.get(Preferences, user_id)
    preferences = PreferencesData.model_validate(stored.data if stored else {})
    cvs = await session.scalars(
        select(CvVersion)
        .where(CvVersion.user_id == user_id, CvVersion.archived_at.is_(None))
        .order_by(CvVersion.is_primary.desc(), CvVersion.created_at.desc())
    )
    candidates: list[Candidate] = []
    roles: list[str] = []
    for cv in cvs:
        profile = CvProfile.model_validate(cv.profile or {})
        if not profile.skills and not profile.experience:
            continue  # nothing to compare with
        cv_roles = search_roles(profile, preferences)
        roles = roles or cv_roles
        text = candidate_for_scoring(profile, preferences)
        candidates.append(
            Candidate(
                cv_id=cv.id,
                text=text,
                hash=text_hash(text),
                embedding_text=candidate_for_embedding(profile, preferences),
                ranker=KeywordRanker(cv_roles, profile.skills),
            )
        )
    return candidates, roles


# Sources write the schedule freely: "Full-time", "full_time", "Jornada completa"…
FULL_TIME_PATTERNS = ("%full%time%", "%fulltime%", "%completa%", "%tiempo completo%")
PART_TIME_PATTERNS = ("%part%time%", "%parttime%", "%parcial%", "%media jornada%")


def _mentions(patterns: Sequence[str]) -> ColumnElement[bool]:
    kind = func.lower(Job.employment_type)
    return or_(*(kind.like(p) for p in patterns))


def eligible_jobs(user_id: uuid.UUID, preferences: PreferencesData) -> list[ColumnElement[bool]]:
    """Hard filters applied before spending any AI call."""
    where: list[ColumnElement[bool]] = [
        Job.closed_at.is_(None),
        Job.duplicate_of_id.is_(None),
        Job.id.not_in(
            select(JobMatch.job_id).where(
                JobMatch.user_id == user_id, JobMatch.state == MatchState.DISMISSED
            )
        ),
    ]
    if preferences.sources:
        where.append(Job.source.in_(preferences.sources))
    if preferences.remote != "any":
        # "unknown" stays: many offers don't say it, and Claude reads the description.
        where.append(Job.remote.in_([preferences.remote, "unknown"]))
    if preferences.schedule != "any":
        # Only hide offers that clearly state the other schedule; unstated ones stay.
        full, part = _mentions(FULL_TIME_PATTERNS), _mentions(PART_TIME_PATTERNS)
        other_only = and_(part, ~full) if preferences.schedule == "full_time" else and_(full, ~part)
        where.append(func.coalesce(other_only, False).is_(False))
    if preferences.min_salary:
        too_low = and_(
            Job.salary_max.is_not(None),
            Job.salary_currency == "EUR",
            Job.salary_period == "year",
            Job.salary_max < preferences.min_salary,
        )
        where.append(func.coalesce(too_low, False).is_(False))
    return where


# ── Background run ─────────────────────────────────────────────────────


class MatchRunner:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        sources: Sequence[JobSource],
        scorer: JobScorer,
        embedder: Embedder | None,
        settings: Settings,
    ) -> None:
        self.session_factory = session_factory
        self.sources = sources
        self.scorer = scorer
        self.embedder = embedder
        self.settings = settings

    async def execute(self, run_id: uuid.UUID) -> None:
        """Never raises: it runs after the response has been sent."""
        async with self.session_factory() as session:
            run = await session.get(MatchRun, run_id)
            if run is None:
                return
            try:
                async with asyncio.timeout(RUN_TIMEOUT.total_seconds()):
                    await self._execute(session, run)
                return
            except ScoringError:
                error = "ai_unavailable"
            except TimeoutError:
                error = "interrupted"
            except Exception:
                log.exception("match_run_failed", run_id=str(run_id))
                error = "internal_error"
        # The session may be broken after an error, so the failure is written with a new one.
        async with self.session_factory() as session:
            run = await session.get(MatchRun, run_id)
            if run is not None:
                run.status, run.error, run.finished_at = RunStatus.FAILED, error, utcnow()
                await session.commit()

    async def _execute(self, session: AsyncSession, run: MatchRun) -> None:
        user_id = run.user_id
        candidates, roles = await load_candidates(session, user_id)
        stored = await session.get(Preferences, user_id)
        preferences = PreferencesData.model_validate(stored.data if stored else {})

        allowed = [
            s for s in self.sources if not preferences.sources or s.info.name in preferences.sources
        ]
        async with _ingest_lock:
            reports = await JobIngestService(session, allowed).sync([SearchQuery(r) for r in roles])
        run.failed_sources = sorted({r.source for r in reports if r.status == "failed"})

        run.status = RunStatus.RANKING
        await session.commit()
        ranked = await self._rank(session, user_id, candidates, preferences)
        chosen = await self._pending(session, user_id, ranked)

        run.status, run.total = RunStatus.SCORING, len(chosen)
        await session.commit()
        await self._score_all(session, run, chosen)

        run.status, run.finished_at = RunStatus.DONE, utcnow()
        await session.commit()
        log.info("match_run_done", run_id=str(run.id), scored=run.scored, failed=run.failed)

    # Preselection

    async def _rank(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        candidates: list[Candidate],
        preferences: PreferencesData,
    ) -> list[Ranked]:
        where = eligible_jobs(user_id, preferences)
        jobs = list(await session.scalars(select(Job).where(*where)))
        by_keywords = await asyncio.to_thread(_rank_by_keywords, jobs, candidates)
        if self.embedder is None:
            return by_keywords
        try:
            vectors = await self.embedder.embed([c.embedding_text for c in candidates], "query")
        except EmbeddingError as exc:
            log.warning("embeddings_unavailable", reason=str(exc))
            return by_keywords
        await self._embed_missing(session, jobs, by_keywords)
        ranked = await self._rank_by_vectors(session, where, candidates, vectors)
        return ranked or by_keywords

    async def _embed_missing(
        self, session: AsyncSession, jobs: list[Job], by_keywords: list[Ranked]
    ) -> None:
        """Embed new or changed offers, the most promising first in case the limit is reached."""
        assert self.embedder is not None  # noqa: S101 - narrowing for mypy
        model = self.embedder.model
        rows = await session.execute(
            select(JobEmbedding.job_id, JobEmbedding.model, JobEmbedding.text_hash)
        )
        stored = {row.job_id: (row.model, row.text_hash) for row in rows}
        texts = {job.id: job_for_embedding(job) for job in jobs}
        pending: list[tuple[uuid.UUID, str]] = []
        for ranked in by_keywords:
            digest = text_hash(texts[ranked.job_id])
            if stored.get(ranked.job_id) != (model, digest):
                pending.append((ranked.job_id, digest))
        pending = pending[:MAX_EMBEDDED_PER_RUN]
        for start in range(0, len(pending), EMBED_BATCH):
            batch = pending[start : start + EMBED_BATCH]
            try:
                vectors = await self.embedder.embed(
                    [texts[job_id] for job_id, _ in batch], "document"
                )
            except EmbeddingError as exc:
                log.warning("embeddings_incomplete", reason=str(exc), missing=len(pending) - start)
                return
            for (job_id, digest), vector in zip(batch, vectors, strict=True):
                await session.merge(
                    JobEmbedding(job_id=job_id, model=model, text_hash=digest, embedding=vector)
                )
            await session.commit()

    async def _rank_by_vectors(
        self,
        session: AsyncSession,
        where: list[ColumnElement[bool]],
        candidates: list[Candidate],
        vectors: list[list[float]],
    ) -> list[Ranked]:
        assert self.embedder is not None  # noqa: S101 - narrowing for mypy
        base = (
            select(Job.id, JobEmbedding.embedding)
            .join(JobEmbedding, JobEmbedding.job_id == Job.id)
            .where(*where, JobEmbedding.model == self.embedder.model)
        )
        pool = self.settings.match_pool_size
        best: dict[uuid.UUID, Ranked] = {}
        use_pgvector = session.get_bind().dialect.name == "postgresql"
        rows = [] if use_pgvector else list(await session.execute(base))
        for candidate, vector in zip(candidates, vectors, strict=True):
            if use_pgvector:
                distance = vector_distance(vector)
                nearest = await session.execute(
                    base.with_only_columns(Job.id, distance.label("distance"))
                    .order_by(distance)
                    .limit(pool)
                )
                scored = [(row[0], 1 - float(row[1])) for row in nearest]
            else:
                scored = [(job_id, cosine(vector, other)) for job_id, other in rows]
            for job_id, similarity in scored:
                if job_id not in best or similarity > best[job_id].similarity:
                    best[job_id] = Ranked(job_id, candidate, similarity)
        return sorted(best.values(), key=lambda r: (-r.similarity, str(r.job_id)))

    async def _pending(
        self, session: AsyncSession, user_id: uuid.UUID, ranked: list[Ranked]
    ) -> list[tuple[Ranked, Job, str]]:
        """The best offers that have no up-to-date score yet, within the user's daily limit."""
        left = self.settings.ai_daily_scores_per_user - await calls_today(session, user_id)
        top = max(0, min(self.settings.match_top_n, left))
        pool = ranked[: self.settings.match_pool_size]
        ids = [r.job_id for r in pool]
        jobs = {j.id: j for j in await session.scalars(select(Job).where(Job.id.in_(ids)))}
        matches = await session.scalars(
            select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id.in_(ids))
        )
        current = {m.job_id: (m.profile_hash, m.job_hash, m.prompt_version) for m in matches}
        pending: list[tuple[Ranked, Job, str]] = []
        for item in pool:
            if len(pending) >= top:
                break
            offer = job_for_scoring(jobs[item.job_id])
            key = (item.candidate.hash, text_hash(offer), PROMPT_VERSION)
            if current.get(item.job_id) != key:
                pending.append((item, jobs[item.job_id], offer))
        return pending

    # Scoring

    async def _score_all(
        self, session: AsyncSession, run: MatchRun, chosen: list[tuple[Ranked, Job, str]]
    ) -> None:
        if not chosen:
            return
        # The first call goes alone: it fills the prompt cache for the rest and, if the service
        # is down or out of credit, the run stops after a single failed call.
        item, _, offer = chosen[0]
        try:
            first = await self.scorer.score(item.candidate.text, offer)
        except ScoringError:
            self._record_failure(session, run)
            await session.commit()
            raise
        await self._save(session, run, chosen[0], first)
        await session.commit()
        for start in range(1, len(chosen), SCORING_CONCURRENCY):
            batch = chosen[start : start + SCORING_CONCURRENCY]
            results = await asyncio.gather(
                *(self.scorer.score(item.candidate.text, offer) for item, _, offer in batch),
                return_exceptions=True,
            )
            for entry, result in zip(batch, results, strict=True):
                if isinstance(result, ScoringError):
                    self._record_failure(session, run)
                elif isinstance(result, BaseException):
                    raise result
                else:
                    await self._save(session, run, entry, result)
            await session.commit()

    def _record_failure(self, session: AsyncSession, run: MatchRun) -> None:
        run.failed += 1
        session.add(
            AiUsage(user_id=run.user_id, feature=FEATURE, model=self.scorer.model, success=False)
        )

    async def _save(
        self,
        session: AsyncSession,
        run: MatchRun,
        entry: tuple[Ranked, Job, str],
        result: ScoreResult,
    ) -> None:
        item, job, offer = entry
        match = await session.scalar(
            select(JobMatch).where(JobMatch.user_id == run.user_id, JobMatch.job_id == job.id)
        )
        if match is None:
            match = JobMatch(user_id=run.user_id, job_id=job.id, state=MatchState.NEW)
            session.add(match)
        match.cv_id = item.candidate.cv_id
        match.similarity = item.similarity
        match.score = result.score
        match.explanation = result.explanation.model_dump()
        match.profile_hash = item.candidate.hash
        match.job_hash = text_hash(offer)
        match.prompt_version = PROMPT_VERSION
        match.model = self.scorer.model
        match.scored_at = utcnow()
        session.add(
            AiUsage(
                user_id=run.user_id,
                feature=FEATURE,
                model=self.scorer.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                latency_ms=result.latency_ms,
            )
        )
        run.scored += 1


def _rank_by_keywords(jobs: list[Job], candidates: list[Candidate]) -> list[Ranked]:
    ranked = []
    for job in jobs:
        # max() keeps the first one on ties, and the primary CV goes first.
        similarity, candidate = max(
            ((c.ranker.score(job), c) for c in candidates), key=lambda pair: pair[0]
        )
        ranked.append(Ranked(job.id, candidate, similarity))
    return sorted(ranked, key=lambda r: (-r.similarity, str(r.job_id)))


def vector_distance(vector: list[float]) -> ColumnElement[float]:
    """Cosine distance in pgvector. The column is declared as JSON with a PostgreSQL variant, so
    its vector operators are only available after telling SQLAlchemy the real type."""
    column = type_coerce(JobEmbedding.embedding, Vector(EMBEDDING_DIMENSIONS))
    distance: ColumnElement[float] = column.cosine_distance(vector)
    return distance


def cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0
