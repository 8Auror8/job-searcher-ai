"""Adapters against invented responses with the real format. No test touches the network."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.jobs.base import JobPosting, SearchQuery, SourceError, Target
from app.services.jobs.companies import Company, load_companies
from app.services.jobs.http import JobHttp
from app.services.jobs.registry import build_sources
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

Handler = Callable[[httpx.Request], httpx.Response]


def http_for(handler: Handler) -> JobHttp:
    return JobHttp(httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def replying(body: Any, seen: list[httpx.Request] | None = None) -> JobHttp:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=body)

    return http_for(handler)


PYTHON = Target(key="python", query=SearchQuery("python"))
ACME = Target(key="acme", board="acme", company="Acme")


async def test_arbeitnow() -> None:
    body = {
        "data": [
            {
                "slug": "dev-1",
                "company_name": "Nimbus GmbH",
                "title": "Entwickler (m/w/d)",
                "description": "<p>Hallo</p><script>alert(1)</script>",
                "remote": True,
                "url": "https://www.arbeitnow.com/jobs/dev-1",
                "tags": ["IT"],
                "job_types": ["full time"],
                "location": "Remote",
                "created_at": 1797426053,
            }
        ]
    }
    [job] = await Arbeitnow(replying(body)).fetch(Target(key="feed"))
    assert (job.external_id, job.remote, job.description) == ("dev-1", "remote", "Hallo")
    assert job.posted_at == datetime.fromtimestamp(1797426053, UTC)


async def test_jobicy_uses_the_spain_filter_and_reads_salary() -> None:
    seen: list[httpx.Request] = []
    body = {
        "jobs": [
            {
                "id": 7,
                "url": "https://jobicy.com/jobs/7-dev",
                "jobTitle": "Python &amp; Data Developer",
                "companyName": "Acme",
                "jobIndustry": ["Software"],
                "jobType": ["Full-Time"],
                "jobGeo": "Germany,  Spain",
                "jobDescription": "<ul><li>One</li><li>Two</li></ul>",
                "pubDate": "2026-12-16T10:47:41+00:00",
                "expiryDate": "2027-01-15T23:59:59+00:00",
                "salaryMin": 40000,
                "salaryMax": 50000,
                "salaryCurrency": "EUR",
                "salaryPeriod": "yearly",
            }
        ]
    }
    [job] = await Jobicy(replying(body, seen)).fetch(PYTHON)
    assert seen[0].url.params["geo"] == "spain"
    assert seen[0].url.params["tag"] == "python"
    assert job.title == "Python & Data Developer"
    assert job.location == "Germany, Spain"
    assert job.description == "- One\n- Two"
    assert (job.salary_min, job.salary_currency, job.salary_period) == (40000, "EUR", "year")


async def test_himalayas_pages_until_empty() -> None:
    pages: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.params["page"]
        pages.append(page)
        if page != "1":
            return httpx.Response(200, json={"jobs": []})
        job = {
            "guid": "https://himalayas.app/companies/acme/jobs/dev",
            "applicationLink": "https://himalayas.app/companies/acme/jobs/dev?utm_source=api",
            "title": "Dev",
            "companyName": "Acme",
            "locationRestrictions": [],
            "categories": ["Backend-Developer"],
            "minSalary": None,
            "maxSalary": None,
            "salaryPeriod": "annual",
            "currency": "USD",
            "pubDate": 1795719509,
            "expiryDate": 1797702880,
        }
        return httpx.Response(200, json={"jobs": [job]})

    [job] = await Himalayas(http_for(handler)).fetch(PYTHON)
    assert pages == ["1", "2"]
    assert job.external_id == "companies/acme/jobs/dev"
    assert job.url.endswith("?utm_source=api")  # terms: link unchanged
    assert job.location == "Worldwide"
    assert job.tags == ["Backend Developer"]


async def test_remoteok_skips_the_legal_notice() -> None:
    body = [
        {"last_updated": 1, "legal": "Please link back"},
        {
            "id": "9",
            "position": "Dev",
            "company": "Acme",
            "url": "https://remoteOK.com/remote-jobs/9",
            "location": "Worldwide",
            "epoch": 1797342008,
            "salary_min": 0,
            "salary_max": 0,
        },
    ]
    [job] = await RemoteOk(replying(body)).fetch(Target(key="feed"))
    assert job.external_id == "9"
    assert (job.salary_min, job.salary_currency) == (None, None)


async def test_greenhouse_unescapes_html_and_uses_our_company_name() -> None:
    seen: list[httpx.Request] = []
    body = {
        "jobs": [
            {
                "id": 1,
                "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/1",
                "title": "Data Engineer",
                "location": {"name": "Remote, Spain"},
                "content": "&lt;p&gt;R&amp;amp;D team&lt;/p&gt;",
                "departments": [{"name": "Data"}],
                "first_published": "2026-12-16T04:49:42-05:00",
                "application_deadline": None,
            }
        ]
    }
    [job] = await Greenhouse(replying(body, seen), []).fetch(ACME)
    assert seen[0].url.path == "/v1/boards/acme/jobs"
    assert (job.company, job.remote, job.description) == ("Acme", "remote", "R&D team")
    assert job.posted_at == datetime(2026, 12, 16, 9, 49, 42, tzinfo=UTC)


async def test_lever_joins_sections_and_locations() -> None:
    body = [
        {
            "id": "a-1",
            "hostedUrl": "https://jobs.lever.co/acme/a-1",
            "text": "Designer",
            "categories": {"allLocations": ["EMEA", "Madrid"], "team": "Design"},
            "country": "ES",
            "workplaceType": "hybrid",
            "createdAt": 1772012537082,
            "descriptionPlain": "Intro",
            "lists": [{"text": "You will", "content": "<li>Design</li>"}],
            "additionalPlain": "Bye",
            "salaryRange": {
                "min": 30000,
                "max": 40000,
                "currency": "EUR",
                "interval": "per-year-salary",
            },
        }
    ]
    [job] = await Lever(replying(body), []).fetch(ACME)
    assert (job.location, job.remote, job.countries) == ("EMEA; Madrid", "hybrid", ["Spain"])
    assert job.description == "Intro\n\nYou will\n- Design\n\nBye"
    assert job.salary_period == "year"
    assert job.posted_at is not None and job.posted_at.year == 2026


@pytest.mark.parametrize(("predicted", "salary"), [("1", None), ("0", 30000)])
async def test_adzuna_ignores_estimated_salaries(predicted: str, salary: float | None) -> None:
    body = {
        "results": [
            {
                "id": "55",
                "redirect_url": "https://www.adzuna.es/land/ad/55",
                "title": "<strong>Python</strong> developer",
                "company": {"display_name": "Acme"},
                "location": {"display_name": "Sevilla"},
                "description": "Short text",
                "created": "2026-12-10T08:00:00Z",
                "salary_min": 30000,
                "salary_max": 30000,
                "salary_is_predicted": predicted,
            }
        ]
    }
    [job] = await Adzuna(replying(body), "id", "key", 20).fetch(PYTHON)
    assert job.title == "Python developer"
    assert job.salary_min == salary


async def test_jooble() -> None:
    seen: list[httpx.Request] = []
    body = {
        "totalCount": 1,
        "jobs": [
            {
                "id": -123,
                "title": "Dev",
                "link": "https://es.jooble.org/desc/-123",
                "location": "Madrid",
                "snippet": "&nbsp;Text <b>bold</b>",
                "updated": "2026-12-10T00:00:00.0000000",
            }
        ],
    }
    [job] = await Jooble(replying(body, seen), "k").fetch(PYTHON)
    assert seen[0].url.scheme == "https"
    assert json.loads(seen[0].content) == {"keywords": "python"}
    assert (job.external_id, job.description) == ("-123", "Text bold")


# ── Robustness and security ────────────────────────────────────────────


async def test_one_bad_offer_does_not_discard_the_rest() -> None:
    good = {"id": "1", "position": "Dev", "url": "https://remoteok.com/1"}
    bad = [{"id": "2"}, {**good, "id": "3", "url": "javascript:alert(1)"}]
    jobs = await RemoteOk(replying([good, *bad])).fetch(Target(key="feed"))
    assert [j.external_id for j in jobs] == ["1"]


@pytest.mark.parametrize("body", [{"message": "changed"}, [{"id": "2"}]])
async def test_unknown_format_is_an_error_not_an_empty_list(body: Any) -> None:
    with pytest.raises(SourceError):
        await RemoteOk(replying(body)).fetch(Target(key="feed"))


async def test_errors_never_contain_the_api_key_and_keyed_sources_do_not_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError(f"failed {request.url}", request=request)

    http = http_for(handler)
    for source in (Jooble(http, "top-secret"), Adzuna(http, "id", "top-secret", 20)):
        with pytest.raises(SourceError) as error:
            await source.fetch(PYTHON)
        assert "top-secret" not in str(error.value)
        assert error.value.__suppress_context__
    assert calls == 2


async def test_open_sources_retry_a_dropped_connection_once() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"jobs": []})

    assert await Jobicy(http_for(handler)).fetch(PYTHON) == []
    assert calls == 2


@pytest.mark.parametrize(
    "response",
    [httpx.Response(429), httpx.Response(302, headers={"location": "https://x.test"})],
)
async def test_non_200_is_an_error(response: httpx.Response) -> None:
    with pytest.raises(SourceError, match="HTTP"):
        await Jobicy(http_for(lambda _: response)).fetch(PYTHON)


async def test_invalid_json_and_huge_responses(monkeypatch: pytest.MonkeyPatch) -> None:
    http = http_for(lambda _: httpx.Response(200, text="<html>"))
    with pytest.raises(SourceError, match="invalid JSON"):
        await http.get("https://x.test")
    monkeypatch.setattr("app.services.jobs.http.MAX_RESPONSE_BYTES", 3)
    with pytest.raises(SourceError, match="too large"):
        await http.get("https://x.test")


def test_posting_rejects_unsafe_urls() -> None:
    for url in ("javascript:alert(1)", "http://plain.test", "data:text/html,x"):
        with pytest.raises(ValidationError):
            JobPosting(external_id="1", url=url, title="x")


# ── Registry and companies ─────────────────────────────────────────────


def names(settings: Settings) -> set[str]:
    return {s.info.name for s in build_sources(settings, replying({}))}


def test_keyed_sources_need_an_explicit_switch(settings: Settings) -> None:
    open_sources = {"greenhouse", "lever", "jobicy", "himalayas", "arbeitnow", "remoteok"}
    keys = {"adzuna_app_id": "a", "adzuna_app_key": "b", "jooble_api_key": "c"}
    assert names(settings.model_copy(update=keys)) == open_sources
    switches = {"adzuna_enabled": True, "jooble_enabled": True}
    assert names(settings.model_copy(update=switches)) == open_sources
    assert names(settings.model_copy(update=keys | switches)) == open_sources | {
        "adzuna",
        "jooble",
    }


def test_company_list_is_valid() -> None:
    assert {"gitlab", "veeva"} <= {c.slug for c in load_companies()}


def test_company_slug_cannot_alter_the_url() -> None:
    with pytest.raises(ValidationError):
        Company(name="x", platform="lever", slug="../admin?x=1")


def test_duplicated_company_is_rejected(tmp_path: Any) -> None:
    file = tmp_path / "c.toml"
    entry = '{ name = "A", platform = "lever", slug = "a" }'
    file.write_text(f"company = [{entry}, {entry}]", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicated"):
        load_companies(file)


def test_search_targets_are_normalised_and_unique() -> None:
    queries = [SearchQuery("Python  Developer"), SearchQuery("python developer"), SearchQuery(" ")]
    assert [t.key for t in Jobicy(replying({})).targets(queries)] == ["python developer"]
