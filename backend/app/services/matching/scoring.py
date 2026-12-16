"""Explained 0-100 score with Claude, checked against the sources (HU-304).

Every strength must quote the candidate's profile and every gap must quote the offer. Quotes that
are not literally there are dropped, so the explanation cannot rest on invented facts (RNF-11).
"""

import time
from dataclasses import dataclass
from typing import Protocol

import anthropic
import structlog
from pydantic import BaseModel

from app.core.config import Settings
from app.core.db import utcnow
from app.services.cv_extraction import load_prompt
from app.services.jobs.normalize import fold

log = structlog.get_logger()

PROMPT_VERSION = "job_match_v2"
MAX_SCORE_IF_LOCATION_EXCLUDED = 15
MAX_POINTS = 4


class _Strength(BaseModel):
    text: str
    cv_quote: str


class _Gap(BaseModel):
    text: str
    offer_quote: str


class MatchOutput(BaseModel):
    """Output contract for the model. The evidence comes before the score on purpose."""

    strengths: list[_Strength]
    gaps: list[_Gap]
    location_compatible: bool
    score: int
    summary: str


class Point(BaseModel):
    text: str
    quote: str


class Explanation(BaseModel):
    summary: str = ""
    strengths: list[Point] = []
    gaps: list[Point] = []
    location_compatible: bool = True
    dropped: int = 0  # points removed because their quote was not found


class ScoringError(Exception):
    """The offer could not be scored."""


@dataclass
class ScoreResult:
    score: int
    explanation: Explanation
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


class JobScorer(Protocol):
    model: str

    async def score(self, candidate: str, offer: str) -> ScoreResult: ...


def _quoted(quote: str, source: str) -> bool:
    needle = fold(quote)
    return bool(needle) and f" {needle} " in source


def check_output(output: MatchOutput, candidate: str, offer: str) -> tuple[int, Explanation]:
    """Drop points without evidence and apply the rules we don't leave to the model."""
    cv, job = f" {fold(candidate)} ", f" {fold(offer)} "
    strengths = [
        Point(text=s.text.strip()[:400], quote=s.cv_quote.strip()[:300])
        for s in output.strengths
        if s.text.strip() and _quoted(s.cv_quote, cv)
    ]
    gaps = [
        Point(text=g.text.strip()[:400], quote=g.offer_quote.strip()[:300])
        for g in output.gaps
        if g.text.strip() and _quoted(g.offer_quote, job)
    ]
    dropped = len(output.strengths) + len(output.gaps) - len(strengths) - len(gaps)
    score = min(max(output.score, 0), 100)
    if not output.location_compatible:
        score = min(score, MAX_SCORE_IF_LOCATION_EXCLUDED)
    return score, Explanation(
        summary=output.summary.strip()[:800],
        strengths=strengths[:MAX_POINTS],
        gaps=gaps[:MAX_POINTS],
        location_compatible=output.location_compatible,
        dropped=dropped,
    )


def _escape(text: str, tag: str) -> str:
    """Third-party text must not be able to close our delimiter (prompt injection)."""
    return text.replace(f"</{tag}", f"</ {tag}")


class ClaudeJobScorer:
    def __init__(self, settings: Settings, client: anthropic.AsyncAnthropic | None = None) -> None:
        self.model = settings.ai_model_matching
        self.client = client or anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key, max_retries=2, timeout=60
        )

    async def score(self, candidate: str, offer: str) -> ScoreResult:
        started = time.perf_counter()
        safe_candidate = _escape(candidate, "candidate")
        safe_offer = _escape(offer, "job_offer")
        try:
            response = await self.client.messages.parse(
                model=self.model,
                max_tokens=8000,
                # Low effort: a bounded, high-volume classification task.
                output_config={"effort": "low"},
                system=load_prompt(PROMPT_VERSION),
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"<candidate>\n{safe_candidate}\n</candidate>",
                                # Instructions + profile repeat for every offer: cache them.
                                "cache_control": {"type": "ephemeral"},
                            },
                            {
                                "type": "text",
                                "text": f"<job_offer>\n{safe_offer}\n</job_offer>\n\n"
                                f"Today is {utcnow():%Y-%m-%d}. "
                                "Assess how well this offer fits the candidate.",
                            },
                        ],
                    }
                ],
                output_format=MatchOutput,
            )
        except anthropic.APIStatusError as exc:
            # `type` says which error it is without exposing any content.
            log.error("ai_call_failed", feature="job_match", status=exc.status_code, type=exc.type)
            raise ScoringError(f"HTTP {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            log.error("ai_call_failed", feature="job_match", error=type(exc).__name__)
            raise ScoringError("connection") from exc
        except ValueError as exc:  # output cut short or not matching the schema
            log.error("ai_bad_output", feature="job_match", error=type(exc).__name__)
            raise ScoringError("bad output") from exc

        if response.stop_reason != "end_turn" or response.parsed_output is None:
            log.error("ai_bad_stop", feature="job_match", stop_reason=response.stop_reason)
            raise ScoringError(str(response.stop_reason))

        score, explanation = check_output(response.parsed_output, candidate, offer)
        usage = response.usage
        cached = usage.cache_read_input_tokens or 0
        written = usage.cache_creation_input_tokens or 0
        log.info("job_scored", cached_tokens=cached, dropped=explanation.dropped)
        return ScoreResult(
            score=score,
            explanation=explanation,
            input_tokens=usage.input_tokens + cached + written,
            output_tokens=usage.output_tokens,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
