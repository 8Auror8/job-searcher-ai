"""Normalisation, storage, caching, quota and deduplication (HU-302)."""

from datetime import timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import utcnow
from app.models import Job, SourceQuota, SourceSync
from app.services.jobs.base import JobPosting, SearchQuery, SourceError, SourceInfo, Target
from app.services.jobs.ingest import STALE_AFTER, JobIngestService, TargetReport
from app.services.jobs.normalize import detect_remote, fingerprint, html_to_text, open_to_spain

Sessions = async_sessionmaker[AsyncSession]


def posting(external_id: str = "1", **values: object) -> JobPosting:
    data = {
        "external_id": external_id,
        "url": f"https://jobs.test/{external_id}",
        "title": "Python Developer",
        "company": "Acme",
        "location": "Madrid",
    }
    return JobPosting.model_validate(data | values)


class FakeSource:
    def __init__(
        self,
        name: str,
        jobs: list[JobPosting],
        *,
        priority: int = 20,
        board: str | None = None,
        cap: int | None = None,
        scheduled: bool = True,
    ) -> None:
        self.info = SourceInfo(
            name, name, "https://x.test", name, timedelta(hours=6), priority, cap, scheduled
        )
        self.jobs, self.board = jobs, board
        self.fail = False
        self.calls = 0

    def targets(self, queries: list[SearchQuery]) -> list[Target]:
        if self.board:
            return [Target(key=self.board, board=self.board)]
        return [Target(key=q.keywords, query=q) for q in queries]

    async def fetch(self, target: Target) -> list[JobPosting]:
        self.calls += 1
        if self.fail:
            raise SourceError("HTTP 500")
        return self.jobs


async def sync(
    sessions: Sessions, *sources: FakeSource, query: str = "python", scheduled: bool = False
) -> list[TargetReport]:
    async with sessions() as session:
        return await JobIngestService(session, sources).sync(
            [SearchQuery(query)], scheduled=scheduled
        )


async def jobs(sessions: Sessions) -> dict[str, Job]:
    async with sessions() as session:
        return {f"{j.source}:{j.external_id}": j for j in await session.scalars(select(Job))}


async def expire_cache(sessions: Sessions) -> None:
    async with sessions() as session:
        await session.execute(update(SourceSync).values(fetched_at=utcnow() - timedelta(days=90)))
        await session.commit()


# ── Normalisation ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("location", "countries", "remote", "expected"),
    [
        ("Madrid", [], "onsite", True),
        ("Málaga, España", [], "unknown", True),
        ("Remote, France; Remote, Spain", [], "remote", True),
        ("Home based - Worldwide", [], "remote", True),
        ("EMEA", [], "remote", True),
        ("Remote", [], "remote", True),
        ("", [], "remote", True),
        ("Global", ["Spain"], "remote", True),
        ("Remote, Netherlands", [], "remote", False),
        ("US Only", [], "remote", False),
        ("Home based - Americas", [], "remote", False),
        ("Berlin", [], "unknown", False),
        ("Europe", [], "onsite", False),
        ("", [], "unknown", False),
    ],
)
def test_open_to_spain(location: str, countries: list[str], remote: str, expected: bool) -> None:
    assert open_to_spain(location, countries, remote) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Remote, Spain", "remote"),
        ("Home-based", "remote"),
        ("Híbrido Madrid", "hybrid"),
        ("Madrid", "unknown"),
    ],
)
def test_detect_remote(text: str, expected: str) -> None:
    assert detect_remote(text) == expected


def test_fingerprint() -> None:
    base = fingerprint("Python Developer", "Acme")
    assert base == fingerprint("python  developer (m/w/d)", "ACME, S.L.")
    assert base == fingerprint("Python Developer (Remote)", "Acme Inc.")
    assert base != fingerprint("Senior Python Developer", "Acme")
    assert base != fingerprint("Python Developer", "Nimbus")
    assert fingerprint("C++ Developer", "Acme") != fingerprint("C# Developer", "Acme")
    assert fingerprint("Python Developer", "") is None


def test_html_to_text_drops_code_and_tags() -> None:
    html = "<style>p{}</style><p>Hi&nbsp;there</p><script>x()</script><img src=x onerror=y>"
    assert html_to_text(html) == "Hi there"
    assert html_to_text(None) == ""


# ── Ingestion ──────────────────────────────────────────────────────────


async def test_stores_only_offers_open_to_spain(session_factory: Sessions) -> None:
    source = FakeSource(
        "a",
        [
            posting("1"),
            posting("2", location="Berlin"),
            posting("3", expires_at=utcnow() - timedelta(days=1)),
        ],
    )
    [report] = await sync(session_factory, source)
    assert (report.status, report.fetched, report.kept, report.new) == ("ok", 3, 1, 1)
    assert set(await jobs(session_factory)) == {"a:1"}


async def test_cache_avoids_repeating_a_search(session_factory: Sessions) -> None:
    source = FakeSource("a", [posting()])
    await sync(session_factory, source)
    [report] = await sync(session_factory, source)
    assert (report.status, source.calls) == ("cached", 1)
    [report] = await sync(session_factory, source, query="java")
    assert (report.status, report.new, source.calls) == ("ok", 0, 2)


async def test_update_keeps_the_same_row(session_factory: Sessions) -> None:
    source = FakeSource("a", [posting()])
    await sync(session_factory, source)
    before = (await jobs(session_factory))["a:1"]
    source.jobs = [posting(title="Lead Python Developer")]
    await expire_cache(session_factory)
    await sync(session_factory, source)
    after = (await jobs(session_factory))["a:1"]
    assert (after.id, after.title) == (before.id, "Lead Python Developer")


async def test_a_failing_source_does_not_affect_the_rest(session_factory: Sessions) -> None:
    broken, good = FakeSource("a", []), FakeSource("b", [posting()])
    broken.fail = True
    reports = await sync(session_factory, broken, good)
    assert [r.status for r in reports] == ["failed", "ok"]
    # A failure is not cached: the next sync tries again.
    await sync(session_factory, broken, good)
    assert (broken.calls, good.calls) == (2, 1)


async def test_failure_does_not_close_the_board(session_factory: Sessions) -> None:
    board = FakeSource("a", [posting()], board="acme")
    await sync(session_factory, board)
    await expire_cache(session_factory)
    board.fail = True
    await sync(session_factory, board)
    assert (await jobs(session_factory))["a:1"].closed_at is None


async def test_board_offers_close_and_reopen(session_factory: Sessions) -> None:
    board = FakeSource("a", [posting("1"), posting("2")], board="acme")
    other = FakeSource("a", [posting("9")], board="nimbus")
    await sync(session_factory, board, other)
    await expire_cache(session_factory)
    board.jobs = [posting("2")]
    await sync(session_factory, board)
    stored = await jobs(session_factory)
    assert stored["a:1"].closed_at is not None
    assert stored["a:2"].closed_at is None
    assert stored["a:9"].closed_at is None  # another company's board

    await expire_cache(session_factory)
    board.jobs = [posting("1"), posting("2")]
    await sync(session_factory, board)
    assert (await jobs(session_factory))["a:1"].closed_at is None


async def test_expired_and_stale_offers_are_closed(session_factory: Sessions) -> None:
    source = FakeSource("a", [posting("1"), posting("2"), posting("3")])
    await sync(session_factory, source)
    async with session_factory() as session:
        past = utcnow() - timedelta(minutes=1)
        stale = utcnow() - STALE_AFTER - timedelta(days=1)
        await session.execute(update(Job).where(Job.external_id == "1").values(expires_at=past))
        await session.execute(update(Job).where(Job.external_id == "2").values(last_seen_at=stale))
        await session.commit()
    await sync(session_factory, source)
    closed = {k for k, j in (await jobs(session_factory)).items() if j.closed_at}
    assert closed == {"a:1", "a:2"}


async def test_call_cap_is_persistent(session_factory: Sessions) -> None:
    def adzuna() -> FakeSource:  # a new instance each time, as after a server restart
        return FakeSource("adzuna", [posting()], cap=2)

    sources = [adzuna() for _ in range(4)]
    sources[0].fail = True  # failed calls are spent too
    statuses = []
    for number, source in enumerate(sources):
        [report] = await sync(session_factory, source, query=f"role {number}")
        statuses.append(report.status)
    assert statuses == ["failed", "ok", "quota", "quota"]
    assert [s.calls for s in sources] == [1, 1, 0, 0]
    async with session_factory() as session:
        quota = await session.get(SourceQuota, "adzuna")
        assert quota is not None and quota.calls == 2


async def test_alerts_never_use_manual_only_sources(session_factory: Sessions) -> None:
    manual = FakeSource("adzuna", [posting()], scheduled=False)
    assert await sync(session_factory, manual, scheduled=True) == []
    assert manual.calls == 0


async def test_duplicates_prefer_the_company_board(session_factory: Sessions) -> None:
    aggregator = FakeSource("agg", [posting("1"), posting("2", title="Other")], priority=30)
    board = FakeSource(
        "board", [posting("a"), posting("b", location="Barcelona")], priority=10, board="acme"
    )
    await sync(session_factory, aggregator)
    await sync(session_factory, aggregator, board)
    stored = await jobs(session_factory)
    assert stored["agg:1"].duplicate_of_id in {stored["board:a"].id, stored["board:b"].id}
    assert stored["agg:2"].duplicate_of_id is None
    # Same title twice in one source: two vacancies, both shown.
    assert stored["board:a"].duplicate_of_id is None
    assert stored["board:b"].duplicate_of_id is None

    # When the board closes its offers, the aggregator's copy is shown again.
    await expire_cache(session_factory)
    board.jobs = []
    await sync(session_factory, board, aggregator)
    assert (await jobs(session_factory))["agg:1"].duplicate_of_id is None
