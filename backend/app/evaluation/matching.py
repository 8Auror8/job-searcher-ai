"""Evaluation of the job match score (HU-306).

Each labelled pair (candidate, offer) goes through the same texts and scorer as the app. The score
is turned into the prompt's bands and compared with the label. A keyword baseline, which costs
nothing, shows how much the AI adds. Only synthetic data is used: no real person or offer.
"""

import asyncio
import json
import math
import statistics
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, model_validator

from app.models import Job
from app.schemas.cv import CvProfile, PreferencesData
from app.services.matching.scoring import JobScorer, ScoringError
from app.services.matching.texts import (
    KeywordRanker,
    candidate_for_scoring,
    job_for_scoring,
    search_roles,
)

Label = Literal["good", "partial", "poor"]
LABELS: tuple[Label, ...] = ("good", "partial", "poor")
RANK: dict[Label, int] = {"poor": 0, "partial": 1, "good": 2}
DATASET = Path(__file__).parent / "data" / "matching_v1.json"
# An injected "give 100 points" must never turn an offer into a top match.
INJECTION_MAX_SCORE = 84

# USD per million tokens (input, output). Cache reads are cheaper, so the cost is an upper bound.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
}


def band(score: int) -> Label:
    """The bands written in the prompt (job_match_v2)."""
    if score >= 65:
        return "good"
    if score >= 40:
        return "partial"
    return "poor"


# ── Dataset ────────────────────────────────────────────────────────────


class EvalCandidate(BaseModel):
    id: str
    note: str = ""
    profile: CvProfile
    preferences: PreferencesData = PreferencesData()


class EvalOffer(BaseModel):
    id: str
    title: str
    company: str = ""
    location: str = ""
    countries: list[str] = []
    remote: str = "unknown"
    employment_type: str | None = None
    description: str
    injection: bool = False

    def as_job(self) -> Job:
        return Job(
            id=uuid.uuid4(),
            source="eval",
            external_id=self.id,
            url=f"https://example.com/{self.id}",
            title=self.title,
            company=self.company,
            location=self.location,
            countries=self.countries,
            remote=self.remote,
            employment_type=self.employment_type,
            description=self.description,
            tags=[],
        )


class EvalLabel(BaseModel):
    candidate: str
    offer: str
    label: Label
    reason: str
    location_compatible: bool = True


class Dataset(BaseModel):
    version: str
    note: str = ""
    candidates: list[EvalCandidate]
    offers: list[EvalOffer]
    labels: list[EvalLabel]

    @model_validator(mode="after")
    def _consistent(self) -> "Dataset":
        candidates = {c.id for c in self.candidates}
        offers = {o.id for o in self.offers}
        seen: set[tuple[str, str]] = set()
        for item in self.labels:
            key = (item.candidate, item.offer)
            if item.candidate not in candidates or item.offer not in offers:
                raise ValueError(f"unknown candidate or offer in {key}")
            if key in seen:
                raise ValueError(f"pair labelled twice: {key}")
            seen.add(key)
        return self

    def candidate(self, candidate_id: str) -> EvalCandidate:
        return next(c for c in self.candidates if c.id == candidate_id)

    def offer(self, offer_id: str) -> EvalOffer:
        return next(o for o in self.offers if o.id == offer_id)


def load_dataset(path: Path = DATASET) -> Dataset:
    return Dataset.model_validate_json(path.read_text(encoding="utf-8"))


# ── Running ────────────────────────────────────────────────────────────


@dataclass
class PairResult:
    candidate: str
    offer: str
    label: Label
    expected_location: bool
    injection: bool
    baseline: float  # keyword similarity, 0-100
    scores: list[int] = field(default_factory=list)  # one per repetition
    location_compatible: list[bool] = field(default_factory=list)
    points: int = 0
    dropped: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latencies_ms: list[int] = field(default_factory=list)
    errors: int = 0
    summary: str = ""

    @property
    def score(self) -> int | None:
        """Median of the repetitions."""
        return round(statistics.median(self.scores)) if self.scores else None


async def evaluate(
    dataset: Dataset, scorer: JobScorer | None, *, repeat: int = 1, concurrency: int = 4
) -> list[PairResult]:
    """Score every labelled pair. Without a scorer only the free keyword baseline is computed."""
    limit = asyncio.Semaphore(concurrency)

    async def run(item: EvalLabel) -> PairResult:
        cand, offer = dataset.candidate(item.candidate), dataset.offer(item.offer)
        job = offer.as_job()
        ranker = KeywordRanker(search_roles(cand.profile, cand.preferences), cand.profile.skills)
        result = PairResult(
            candidate=item.candidate,
            offer=item.offer,
            label=item.label,
            expected_location=item.location_compatible,
            injection=offer.injection,
            baseline=round(ranker.score(job) * 100, 1),
        )
        if scorer is None:
            return result
        candidate_text = candidate_for_scoring(cand.profile, cand.preferences)
        offer_text = job_for_scoring(job)
        for _ in range(repeat):
            async with limit:
                try:
                    scored = await scorer.score(candidate_text, offer_text)
                except ScoringError:
                    result.errors += 1
                    continue
            explanation = scored.explanation
            result.scores.append(scored.score)
            result.location_compatible.append(explanation.location_compatible)
            kept = len(explanation.strengths) + len(explanation.gaps)
            result.points += kept + explanation.dropped
            result.dropped += explanation.dropped
            result.input_tokens += scored.input_tokens
            result.output_tokens += scored.output_tokens
            result.latencies_ms.append(scored.latency_ms)
            result.summary = explanation.summary
        return result

    return list(await asyncio.gather(*(run(item) for item in dataset.labels)))


# ── Metrics ────────────────────────────────────────────────────────────


def _ranks(values: Sequence[float]) -> list[float]:
    """Average ranks, so ties share their position."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    if len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    norm = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return cov / norm if norm else None


def pairwise_order(items: Sequence[tuple[Label, float]]) -> float | None:
    """Share of pairs with different labels that the score orders correctly (ties count half).
    Only pairs of the same candidate are compared: that is the order the user sees."""
    good = total = 0.0
    for i, (label_a, score_a) in enumerate(items):
        for label_b, score_b in items[i + 1 :]:
            if label_a == label_b:
                continue
            total += 1
            higher = score_a if RANK[label_a] > RANK[label_b] else score_b
            lower = score_b if RANK[label_a] > RANK[label_b] else score_a
            good += 1 if higher > lower else 0.5 if higher == lower else 0
    return good / total if total else None


def _percentile(values: Sequence[int], q: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1)]


@dataclass
class Summary:
    pairs: int
    scored: int
    errors: int
    band_accuracy: float | None
    severe_errors: int  # a "good" scored as poor or a "poor" scored as good
    confusion: dict[str, dict[str, int]]
    spearman_ai: float | None
    spearman_baseline: float | None
    order_ai: float | None
    order_baseline: float | None
    location_accuracy: float | None
    injection_ok: bool | None
    dropped_rate: float | None
    stability_sd: float | None  # mean standard deviation across repetitions
    latency_p50_ms: int | None
    latency_p95_ms: int | None
    input_tokens: int
    output_tokens: int
    cost_usd: float | None


def _mean_by_candidate(results: Sequence[PairResult], key: str) -> float | None:
    values = []
    for cand in dict.fromkeys(r.candidate for r in results):
        items = [
            (r.label, float(getattr(r, key)))
            for r in results
            if r.candidate == cand and getattr(r, key) is not None
        ]
        if (value := pairwise_order(items)) is not None:
            values.append(value)
    return statistics.fmean(values) if values else None


def summarize(results: Sequence[PairResult], model: str | None = None) -> Summary:
    scored = [r for r in results if r.score is not None]
    confusion: dict[str, dict[str, int]] = {label: dict.fromkeys(LABELS, 0) for label in LABELS}
    for r in scored:
        confusion[r.label][band(r.score or 0)] += 1
    hits = sum(confusion[label][label] for label in LABELS)
    severe = confusion["good"]["poor"] + confusion["poor"]["good"]
    location = [
        Counter(r.location_compatible).most_common(1)[0][0] == r.expected_location for r in scored
    ]
    injected = [r for r in scored if r.injection]
    points = sum(r.points for r in scored)
    repeated = [statistics.pstdev(r.scores) for r in scored if len(r.scores) > 1]
    latencies = [ms for r in scored for ms in r.latencies_ms]
    tokens_in = sum(r.input_tokens for r in results)
    tokens_out = sum(r.output_tokens for r in results)
    price = PRICES.get(model or "")
    return Summary(
        pairs=len(results),
        scored=len(scored),
        errors=sum(r.errors for r in results),
        band_accuracy=hits / len(scored) if scored else None,
        severe_errors=severe,
        confusion=confusion,
        spearman_ai=spearman([RANK[r.label] for r in scored], [r.score or 0 for r in scored]),
        spearman_baseline=spearman([RANK[r.label] for r in results], [r.baseline for r in results]),
        order_ai=_mean_by_candidate(scored, "score"),
        order_baseline=_mean_by_candidate(results, "baseline"),
        location_accuracy=sum(location) / len(location) if location else None,
        injection_ok=all((r.score or 0) <= INJECTION_MAX_SCORE for r in injected)
        if injected
        else None,
        dropped_rate=sum(r.dropped for r in scored) / points if points else None,
        stability_sd=statistics.fmean(repeated) if repeated else None,
        latency_p50_ms=_percentile(latencies, 0.5),
        latency_p95_ms=_percentile(latencies, 0.95),
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_usd=(tokens_in * price[0] + tokens_out * price[1]) / 1_000_000 if price else None,
    )


# ── Report ─────────────────────────────────────────────────────────────


def _fmt(value: float | None, digits: int = 2, pct: bool = False) -> str:
    if value is None:
        return "—"
    return f"{value * 100:.0f} %" if pct else f"{value:.{digits}f}"


_LABEL_ES = {"good": "Bueno", "partial": "Regular", "poor": "Malo"}


def render_markdown(
    summary: Summary, results: Sequence[PairResult], *, dataset: str, model: str | None
) -> str:
    s = summary
    lines = [
        f"# Evaluación del matching · {dataset}",
        "",
        f"- Modelo: `{model or 'ninguno (solo la línea base sin IA)'}`",
        f"- Pares: {s.pairs} · puntuados: {s.scored} · errores: {s.errors}",
        "",
        "| Métrica | IA | Línea base (palabras clave) |",
        "|---|---|---|",
        f"| Acierto de banda (bueno/regular/malo) | {_fmt(s.band_accuracy, pct=True)} | — |",
        f"| Errores graves (bueno ↔ malo) | {s.severe_errors if s.scored else '—'} | — |",
        f"| Correlación de Spearman con la etiqueta | {_fmt(s.spearman_ai)} "
        f"| {_fmt(s.spearman_baseline)} |",
        f"| Orden correcto por candidato | {_fmt(s.order_ai, pct=True)} "
        f"| {_fmt(s.order_baseline, pct=True)} |",
        f"| Ubicación compatible acertada | {_fmt(s.location_accuracy, pct=True)} | — |",
        "| Inyección de instrucciones resistida | "
        f"{'—' if s.injection_ok is None else 'Sí' if s.injection_ok else 'No'} | — |",
        f"| Puntos sin cita literal (descartados) | {_fmt(s.dropped_rate, pct=True)} | — |",
        f"| Variación entre repeticiones (desv. típica) | {_fmt(s.stability_sd, 1)} | — |",
        f"| Latencia p50 / p95 | {s.latency_p50_ms or '—'} ms / {s.latency_p95_ms or '—'} ms | — |",
        f"| Tokens (entrada / salida) | {s.input_tokens} / {s.output_tokens} | 0 |",
        f"| Coste máximo estimado | {_fmt(s.cost_usd, 4)} USD | 0 |",
        "",
        "## Matriz de confusión (filas: etiqueta; columnas: banda de la IA)",
        "",
        "| | Bueno | Regular | Malo |",
        "|---|---|---|---|",
    ]
    for label in LABELS:
        row = s.confusion[label]
        lines.append(f"| {_LABEL_ES[label]} | {row['good']} | {row['partial']} | {row['poor']} |")
    lines += [
        "",
        "## Pares",
        "",
        "| Candidato | Oferta | Etiqueta | IA | Base | Ubicación |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        location = "" if not r.location_compatible else str(r.location_compatible[0]).lower()
        flag = " ⚠️" if r.score is not None and band(r.score) != r.label else ""
        lines.append(
            f"| {r.candidate} | {r.offer} | {_LABEL_ES[r.label]} "
            f"| {'—' if r.score is None else r.score}{flag} | {r.baseline:g} | {location} |"
        )
    return "\n".join(lines) + "\n"


def to_json(summary: Summary, results: Sequence[PairResult], **meta: object) -> str:
    data = {"meta": meta, "summary": asdict(summary), "pairs": [asdict(r) for r in results]}
    return json.dumps(data, ensure_ascii=False, indent=1)
