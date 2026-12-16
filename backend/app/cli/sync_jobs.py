"""Fetch job offers into the database configured in DATABASE_URL.

Usage: python -m app.cli.sync_jobs "python developer" "data engineer"
"""

import argparse
import asyncio
import sys

from app.core.config import get_settings
from app.core.db import SessionLocal, engine
from app.core.logging import configure_logging
from app.services.jobs.base import SearchQuery
from app.services.jobs.http import JobHttp, build_client
from app.services.jobs.ingest import JobIngestService
from app.services.jobs.registry import build_sources


async def run(keywords: list[str]) -> int:
    async with build_client() as client, SessionLocal() as session:
        service = JobIngestService(session, build_sources(get_settings(), JobHttp(client)))
        reports = await service.sync([SearchQuery(k) for k in keywords])
    await engine.dispose()
    return 1 if all(r.status == "failed" for r in reports) else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync job offers from the approved sources.")
    parser.add_argument("keywords", nargs="+", help='job titles, e.g. "python developer"')
    args = parser.parse_args()
    configure_logging(json=False)
    sys.exit(asyncio.run(run(args.keywords)))


if __name__ == "__main__":
    main()
