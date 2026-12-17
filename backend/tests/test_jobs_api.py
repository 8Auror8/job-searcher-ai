"""Search runs and scored offers, end to end with fake sources and fake AI."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api import deps
from app.core.config import Settings
from app.core.db import utcnow
from app.models import EMBEDDING_DIMENSIONS, AiUsage, Consent, Job, JobEmbedding, JobMatch, MatchRun
from app.services.matching.embeddings import EmbeddingError, InputType
from app.services.matching.scoring import Explanation, Point, ScoreResult, ScoringError
from app.services.matching.service import RUN_TIMEOUT, MatchRunner
from tests.conftest import FakeMailer, csrf, login, register_and_verify
from tests.test_job_ingest import FakeSource, expire_cache, posting

Sessions = async_sessionmaker[AsyncSession]


@dataclass
class FakeScorer:
    model: str = "fake-model"
    fail_on: str | None = None
    offers: list[str] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)

    async def score(self, candidate: str, offer: str) -> ScoreResult:
        self.offers.append(offer)
        self.candidates.append(candidate)
        if self.fail_on is not None and self.fail_on in offer:
            raise ScoringError("HTTP 400")
        score = 90 if "Python" in offer else 30
        strengths = [Point(text="Dominas Python", quote="Python")]
        return ScoreResult(score, Explanation(summary="Ok", strengths=strengths), 1000, 100, 5)


@dataclass
class FakeEmbedder:
    """Two meaningful dimensions: "python" and "design"."""

    model: str = "fake-embedding"
    fail_documents: bool = False
    fail_all: bool = False
    texts: list[str] = field(default_factory=list)

    async def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        if self.fail_all or (self.fail_documents and input_type == "document"):
            raise EmbeddingError("HTTP 429")
        self.texts += texts
        rest = [0.0] * (EMBEDDING_DIMENSIONS - 3)
        return [
            [float("python" in t.lower()), float("design" in t.lower()), 0.1, *rest] for t in texts
        ]


@dataclass
class Stack:
    """The pieces of the run that tests control."""

    client: AsyncClient
    runner: MatchRunner
    source: FakeSource
    scorer: FakeScorer
    embedder: FakeEmbedder
    settings: Settings

    async def run(self, **body: Any) -> dict[str, Any]:
        started = await self.client.post(
            "/api/jobs/runs", json={"consent": True} | body, headers=csrf(self.client)
        )
        assert started.status_code == 202, started.text
        assert started.json()["status"] == "searching"
        return (await self.client.get("/api/jobs/runs/latest")).json()

    async def matches(self, query: str = "") -> list[dict[str, Any]]:
        resp = await self.client.get(f"/api/jobs/matches{query}")
        assert resp.status_code == 200, resp.text
        assert resp.json()["total"] >= len(resp.json()["items"])
        return resp.json()["items"]

    async def save_cv(self, name: str = "CV", **profile: Any) -> str:
        cv = await self.client.post(
            "/api/cvs/blank", json={"name": name}, headers=csrf(self.client)
        )
        cv_id = cv.json()["id"]
        data = {"skills": ["Python"], "experience": [{"title": "Python Developer"}]} | profile
        resp = await self.client.put(
            f"/api/cvs/{cv_id}/profile", json=data, headers=csrf(self.client)
        )
        assert resp.status_code == 200
        return cv_id

    async def save_preferences(self, **prefs: Any) -> None:
        resp = await self.client.put("/api/preferences", json=prefs, headers=csrf(self.client))
        assert resp.status_code == 200


@pytest.fixture
async def stack(
    client: AsyncClient, mailer: FakeMailer, session_factory: Sessions, settings: Settings
) -> AsyncIterator[Stack]:
    source = FakeSource(
        "jobicy",
        [
            posting("1", title="Python Developer", remote="remote"),
            posting("2", title="Python Lead", remote="hybrid"),
            posting("3", title="Designer", description="Design things", remote="unknown"),
        ],
    )
    scorer, embedder = FakeScorer(), FakeEmbedder()
    runner = MatchRunner(session_factory, [source], scorer, embedder, settings)
    app = client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[deps.get_match_runner] = lambda: runner
    await register_and_verify(client, mailer)
    await login(client)
    yield Stack(client, runner, source, scorer, embedder, settings)


async def count(sessions: Sessions, model: Any) -> int:
    async with sessions() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


# ── Happy path ─────────────────────────────────────────────────────────


async def test_run_scores_offers_and_lists_them_with_attribution(stack: Stack) -> None:
    cv_id = await stack.save_cv()
    run = await stack.run()
    assert (run["status"], run["total"], run["scored"], run["failed"]) == ("done", 3, 3, 0)

    items = await stack.matches()
    assert [i["score"] for i in items] == [90, 90, 30]
    first = items[0]
    assert first["source"]["attribution"] == "Oferta de Jobicy"
    assert first["url"].startswith("https://")
    assert first["cv_id"] == cv_id
    assert first["explanation"]["strengths"][0]["quote"] == "Python"

    detail = await stack.client.get(f"/api/jobs/matches/{items[-1]['id']}")
    assert detail.json()["description"] == "Design things"


async def test_second_run_does_not_pay_twice(stack: Stack, session_factory: Sessions) -> None:
    await stack.save_cv()
    await stack.run()
    embedded = len(stack.embedder.texts)
    run = await stack.run()
    assert (run["status"], run["total"]) == ("done", 0)
    assert len(stack.scorer.offers) == 3
    assert len(stack.embedder.texts) == embedded + 1  # only the candidate
    assert await count(session_factory, JobMatch) == 3


async def test_changes_are_scored_again(stack: Stack, session_factory: Sessions) -> None:
    cv_id = await stack.save_cv()
    await stack.run()
    stack.source.jobs[2] = posting("3", title="Designer", description="Now with Python")
    await expire_cache(session_factory)
    assert (await stack.run())["total"] == 1

    data = {"skills": ["Python", "Go"], "experience": [{"title": "Python Developer"}]}
    await stack.client.put(f"/api/cvs/{cv_id}/profile", json=data, headers=csrf(stack.client))
    assert (await stack.run())["total"] == 3
    assert await count(session_factory, JobMatch) == 3


async def test_each_offer_uses_the_cv_that_fits_best(stack: Stack) -> None:
    python_cv = await stack.save_cv("Python")
    design_cv = await stack.save_cv(
        "Design", skills=["Design"], experience=[{"title": "Design Lead"}]
    )
    await stack.run()
    used = {i["title"]: i["cv_id"] for i in await stack.matches()}
    assert used == {
        "Python Developer": python_cv,
        "Python Lead": python_cv,
        "Designer": design_cv,
    }


# ── Filters and state ──────────────────────────────────────────────────


async def test_list_filters(stack: Stack, session_factory: Sessions) -> None:
    await stack.save_cv()
    await stack.run()
    async with session_factory() as session:
        recent = utcnow() - timedelta(days=1)
        await session.execute(update(Job).where(Job.external_id == "1").values(posted_at=recent))
        await session.commit()

    async def titles(query: str) -> list[str]:
        return sorted(i["title"] for i in await stack.matches(query))

    assert await titles("?min_score=50") == ["Python Developer", "Python Lead"]
    assert await titles("?remote=hybrid") == ["Python Lead"]
    assert await titles("?source=lever") == []
    assert await titles("?posted_within_days=7") == ["Python Developer"]
    assert len(await titles("?limit=1&offset=1")) == 1
    assert (await stack.client.get("/api/jobs/matches?min_score=101")).status_code == 422


async def test_save_and_dismiss(stack: Stack, session_factory: Sessions) -> None:
    await stack.save_cv()
    await stack.run()
    python, _, designer = await stack.matches()

    async def mark(match: dict[str, Any], state: str) -> None:
        resp = await stack.client.patch(
            f"/api/jobs/matches/{match['id']}", json={"state": state}, headers=csrf(stack.client)
        )
        assert resp.json()["state"] == state

    await mark(python, "saved")
    await mark(designer, "dismissed")
    assert designer["id"] not in {i["id"] for i in await stack.matches()}
    assert [i["id"] for i in await stack.matches("?state=dismissed")] == [designer["id"]]

    # A closed offer leaves the list, but a saved one is kept and marked.
    async with session_factory() as session:
        await session.execute(update(Job).values(closed_at=utcnow()))
        await session.commit()
    assert await stack.matches() == []
    [saved] = await stack.matches("?state=saved")
    assert (saved["id"], saved["closed"]) == (python["id"], True)


async def test_preferences_filter_before_calling_the_ai(
    stack: Stack, session_factory: Sessions
) -> None:
    await stack.save_cv()
    salary = {"salary_currency": "EUR", "salary_period": "year"}
    stack.source.jobs += [
        posting("4", title="Cheap Python", remote="remote", salary_max=20000, **salary),
        posting("5", title="Good Python", remote="remote", salary_max=60000, **salary),
    ]
    await stack.save_preferences(remote="remote", min_salary=40000)
    await stack.run()
    # No salary or no work mode in the offer is not a reason to hide it.
    assert {i["title"] for i in await stack.matches()} == {
        "Python Developer",
        "Good Python",
        "Designer",
    }


@pytest.mark.parametrize(
    ("schedule", "hidden"), [("full_time", "Part Python"), ("part_time", "Full Python")]
)
async def test_schedule_hides_only_offers_that_state_the_other_one(
    stack: Stack, schedule: str, hidden: str
) -> None:
    await stack.save_cv()
    stack.source.jobs += [
        posting("6", title="Part Python", employment_type="Part-time"),
        posting("7", title="Full Python", employment_type="Jornada completa"),
        posting("8", title="Both Python", employment_type="Full-time, Part-time"),
    ]
    await stack.save_preferences(schedule=schedule)
    await stack.run()
    titles = {i["title"] for i in await stack.matches()}
    shown = {"Part Python", "Full Python", "Both Python"} - {hidden}
    assert hidden not in titles
    assert shown <= titles
    assert "Python Developer" in titles  # offers that do not say it stay


async def test_unselected_sources_are_not_called(stack: Stack) -> None:
    await stack.save_cv()
    await stack.save_preferences(sources=["lever"])
    run = await stack.run()
    assert (run["status"], run["total"], stack.source.calls) == ("done", 0, 0)


# ── Failures and limits ────────────────────────────────────────────────


async def test_without_voyage_keywords_are_used(stack: Stack, session_factory: Sessions) -> None:
    await stack.save_cv()
    stack.runner.embedder = None
    assert (await stack.run())["scored"] == 3
    assert await count(session_factory, JobEmbedding) == 0


@pytest.mark.parametrize("failure", ["fail_all", "fail_documents"])
async def test_voyage_failures_do_not_stop_the_run(stack: Stack, failure: str) -> None:
    await stack.save_cv()
    setattr(stack.embedder, failure, True)
    run = await stack.run()
    assert (run["status"], run["scored"]) == ("done", 3)


async def test_run_stops_after_one_failed_call_when_claude_is_down(
    stack: Stack, session_factory: Sessions
) -> None:
    await stack.save_cv()
    stack.scorer.fail_on = ""
    run = await stack.run()
    assert (run["status"], run["error"], run["failed"]) == ("failed", "ai_unavailable", 1)
    assert len(stack.scorer.offers) == 1
    stack.scorer.fail_on = None
    assert (await stack.run())["status"] == "done"  # a failed run does not block the next one


async def test_one_failed_offer_does_not_stop_the_rest(stack: Stack) -> None:
    await stack.save_cv()
    stack.scorer.fail_on = "Designer"
    run = await stack.run()
    assert (run["status"], run["scored"], run["failed"]) == ("done", 2, 1)


async def test_failed_sources_are_reported(stack: Stack) -> None:
    await stack.save_cv()
    stack.source.fail = True
    run = await stack.run()
    assert (run["status"], run["failed_sources"]) == ("done", ["jobicy"])


async def test_unexpected_errors_are_contained(stack: Stack) -> None:
    await stack.save_cv()
    stack.runner.sources = [object()]  # type: ignore[list-item]
    run = await stack.run()
    assert (run["status"], run["error"]) == ("failed", "internal_error")


async def test_daily_limit_is_separate_from_cv_extraction(
    stack: Stack, session_factory: Sessions
) -> None:
    await stack.save_cv()
    stack.settings.ai_daily_scores_per_user = 2
    assert (await stack.run())["total"] == 2
    again = await stack.client.post("/api/jobs/runs", json={}, headers=csrf(stack.client))
    assert again.status_code == 429
    assert again.json()["error"]["code"] == "score_quota_exceeded"
    async with session_factory() as session:
        features = set(await session.scalars(select(AiUsage.feature)))
    assert features == {"job_match"}


async def test_run_preconditions(stack: Stack, session_factory: Sessions) -> None:
    async def attempt(**body: Any) -> tuple[int, str]:
        resp = await stack.client.post("/api/jobs/runs", json=body, headers=csrf(stack.client))
        return resp.status_code, resp.json()["error"]["code"]

    assert await attempt() == (409, "no_cv")
    cv_id = await stack.save_cv(experience=[])
    assert await attempt() == (409, "no_roles")
    await stack.save_preferences(roles=["Python Developer"])
    assert await attempt() == (400, "consent_required")  # hand-written CV: never asked before
    assert stack.scorer.offers == []

    async with session_factory() as session:
        run = MatchRun(user_id=await _user_id(session, cv_id), status="scoring")
        session.add(run)
        await session.commit()
    assert await attempt(consent=True) == (409, "run_in_progress")

    # A run interrupted by a server restart must not block the user forever.
    async with session_factory() as session:
        old = utcnow() - RUN_TIMEOUT - timedelta(minutes=1)
        await session.execute(update(MatchRun).values(created_at=old))
        await session.commit()
    latest = (await stack.client.get("/api/jobs/runs/latest")).json()
    assert (latest["status"], latest["error"]) == ("failed", "interrupted")
    assert (await stack.run())["status"] == "done"


async def test_consent_to_an_older_policy_is_not_enough(
    stack: Stack, session_factory: Sessions
) -> None:
    """Consents given before Voyage was added do not cover sending data to it."""
    cv_id = await stack.save_cv()
    async with session_factory() as session:
        user_id = await _user_id(session, cv_id)
        session.add(Consent(user_id=user_id, kind="cv_processing", policy_version="2026-11"))
        await session.commit()
    resp = await stack.client.post("/api/jobs/runs", json={}, headers=csrf(stack.client))
    assert resp.json()["error"]["code"] == "consent_required"
    assert stack.embedder.texts == []
    assert (await stack.run(consent=True))["status"] == "done"


async def _user_id(session: AsyncSession, cv_id: str) -> uuid.UUID:
    from app.models import CvVersion

    cv = await session.get(CvVersion, uuid.UUID(cv_id))
    assert cv is not None
    return cv.user_id


async def test_without_ai_key(client: AsyncClient, mailer: FakeMailer) -> None:
    await register_and_verify(client, mailer)
    await login(client)
    resp = await client.post("/api/jobs/runs", json={}, headers=csrf(client))
    assert (resp.status_code, resp.json()["error"]["code"]) == (503, "ai_unavailable")
    assert (await client.get("/api/jobs/runs/latest")).json() is None


# ── Authorisation ──────────────────────────────────────────────────────


async def test_endpoints_require_a_session(client: AsyncClient) -> None:
    for method, path in [
        ("GET", "/api/jobs/matches"),
        ("GET", "/api/jobs/runs/latest"),
        ("GET", f"/api/jobs/matches/{uuid.uuid4()}"),
        ("POST", "/api/jobs/runs"),
        ("PATCH", f"/api/jobs/matches/{uuid.uuid4()}"),
    ]:
        body = {"json": {"state": "saved"}} if method != "GET" else {}
        resp = await client.request(method, path, **body)
        assert resp.status_code == 401, path


async def test_users_cannot_see_or_change_other_users_matches(
    stack: Stack, mailer: FakeMailer
) -> None:
    await stack.save_cv()
    await stack.run()
    match_id = (await stack.matches())[0]["id"]

    app = stack.client._transport.app  # type: ignore[attr-defined]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as other:
        await register_and_verify(other, mailer, "bob@example.com")
        await login(other, "bob@example.com")
        assert (await other.get("/api/jobs/matches")).json() == {"items": [], "total": 0}
        assert (await other.get("/api/jobs/runs/latest")).json() is None
        assert (await other.get(f"/api/jobs/matches/{match_id}")).status_code == 404
        resp = await other.patch(
            f"/api/jobs/matches/{match_id}", json={"state": "dismissed"}, headers=csrf(other)
        )
        assert resp.status_code == 404
    assert (await stack.matches())[0]["state"] == "new"
