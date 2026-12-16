"""Fetch → filter → store → deduplicate (HU-302).

Each target is committed on its own, so a source that fails never affects the others.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_utc, utcnow
from app.models import Job, SourceQuota, SourceSync
from app.services.jobs.base import JobPosting, JobSource, SearchQuery, SourceError, Target
from app.services.jobs.normalize import fingerprint, open_to_spain

log = structlog.get_logger()

# Offers that no fetch has returned for this long are considered closed.
STALE_AFTER = timedelta(days=30)
_CHUNK = 500  # keeps IN (...) lists under the database parameter limits


@dataclass
class TargetReport:
    source: str
    target: str
    status: str  # ok | cached | failed | quota
    fetched: int = 0
    kept: int = 0
    new: int = 0
    error: str | None = None


class JobIngestService:
    def __init__(self, session: AsyncSession, sources: Sequence[JobSource]) -> None:
        self.session = session
        self.sources = sources

    async def sync(
        self, queries: list[SearchQuery], *, scheduled: bool = False
    ) -> list[TargetReport]:
        reports: list[TargetReport] = []
        for source in self.sources:
            if scheduled and not source.info.scheduled:
                continue
            for target in source.targets(queries):
                report = await self._sync_target(source, target)
                log.info("job_source_synced", **asdict(report))
                reports.append(report)
        await self._close_outdated()
        await self._mark_duplicates()
        await self.session.commit()
        return reports

    async def _sync_target(self, source: JobSource, target: Target) -> TargetReport:
        info = source.info
        report = TargetReport(info.name, target.key, "ok")
        now = utcnow()
        sync = await self.session.get(SourceSync, (info.name, target.key))
        if sync and as_utc(sync.fetched_at) > now - info.min_interval:
            report.status = "cached"
            return report
        if info.call_cap is not None and not await self._spend_call(info.name, info.call_cap):
            report.status = "quota"
            return report

        try:
            postings = await source.fetch(target)
        except SourceError as exc:
            report.status, report.error = "failed", str(exc)
            return report

        kept = {
            p.external_id: p
            for p in postings
            if open_to_spain(p.location, p.countries, p.remote)
            and not (p.expires_at and p.expires_at <= now)
        }
        report.fetched, report.kept = len(postings), len(kept)
        report.new = await self._store(info.name, target.board, kept, now)
        if target.board is not None:
            await self._close_missing(info.name, target.board, set(kept), now)
        if sync:
            sync.fetched_at, sync.kept = now, len(kept)
        else:
            self.session.add(
                SourceSync(source=info.name, key=target.key, fetched_at=now, kept=len(kept))
            )
        await self.session.commit()
        return report

    async def _spend_call(self, source: str, cap: int) -> bool:
        """Count the call BEFORE making it, atomically, so the cap holds even after a crash."""
        if await self.session.get(SourceQuota, source) is None:
            self.session.add(SourceQuota(source=source, calls=0))
            await self.session.flush()
        spent = await self.session.scalar(
            update(SourceQuota)
            .where(SourceQuota.source == source, SourceQuota.calls < cap)
            .values(calls=SourceQuota.calls + 1)
            .returning(SourceQuota.calls)
            .execution_options(synchronize_session=False)
        )
        await self.session.commit()
        return spent is not None

    async def _store(
        self, source: str, board: str | None, postings: dict[str, JobPosting], now: datetime
    ) -> int:
        ids = list(postings)
        existing: dict[str, Job] = {}
        for start in range(0, len(ids), _CHUNK):
            rows = await self.session.scalars(
                select(Job).where(
                    Job.source == source, Job.external_id.in_(ids[start : start + _CHUNK])
                )
            )
            existing.update({job.external_id: job for job in rows})
        for external_id, posting in postings.items():
            job = existing.get(external_id)
            if job is None:
                job = Job(source=source, external_id=external_id, first_seen_at=now)
                self.session.add(job)
            for name, value in posting.model_dump(exclude={"external_id"}).items():
                setattr(job, name, value)
            job.board = board
            job.fingerprint = fingerprint(posting.title, posting.company)
            job.last_seen_at = now
            job.closed_at = None
        await self.session.flush()
        return len(postings) - len(existing)

    async def _close(self, now: datetime, *conditions: Any) -> None:
        await self.session.execute(
            update(Job)
            .where(Job.closed_at.is_(None), *conditions)
            .values(closed_at=now)
            .execution_options(synchronize_session=False)
        )

    async def _close_missing(
        self, source: str, board: str, listed: set[str], now: datetime
    ) -> None:
        """A company board is a complete list: what is no longer there has been closed.

        Compares ids, not `last_seen_at`: two quick syncs can share the same clock reading."""
        rows = await self.session.execute(
            select(Job.id, Job.external_id).where(
                Job.source == source, Job.board == board, Job.closed_at.is_(None)
            )
        )
        gone = [row.id for row in rows if row.external_id not in listed]
        for start in range(0, len(gone), _CHUNK):
            await self._close(now, Job.id.in_(gone[start : start + _CHUNK]))

    async def _close_outdated(self) -> None:
        now = utcnow()
        await self._close(now, or_(Job.expires_at <= now, Job.last_seen_at < now - STALE_AFTER))

    async def _mark_duplicates(self) -> None:
        """The same role at the same company in several sources is shown once, preferring the
        company's own board. Repeated titles inside ONE source are different vacancies (for
        example, one per city) and all of them are kept."""
        priority = {s.info.name: s.info.priority for s in self.sources}
        rows = await self.session.execute(
            select(Job.id, Job.source, Job.fingerprint, Job.duplicate_of_id)
            .where(Job.closed_at.is_(None), Job.fingerprint.is_not(None))
            .order_by(Job.first_seen_at, Job.id)
        )
        groups = defaultdict(list)
        for row in rows:
            groups[row.fingerprint].append(row)
        changes = []
        for group in groups.values():
            best = min(group, key=lambda r: (priority.get(r.source, 100), r.source))
            for row in group:
                canonical = None if row.source == best.source else best.id
                if row.duplicate_of_id != canonical:
                    changes.append({"id": row.id, "duplicate_of_id": canonical})
        if changes:
            await self.session.execute(update(Job), changes)
