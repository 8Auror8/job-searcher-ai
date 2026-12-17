"""HU-306: the matching evaluation, run with fake scorers (no AI calls, no cost)."""

import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from app.cli import eval_matching
from app.evaluation.matching import (
    INJECTION_MAX_SCORE,
    Dataset,
    band,
    evaluate,
    load_dataset,
    pairwise_order,
    render_markdown,
    spearman,
    summarize,
)
from app.services.matching.scoring import Explanation, Point, ScoreResult, ScoringError

SCORE_FOR = {"good": 90, "partial": 50, "poor": 10}


@dataclass
class OracleScorer:
    """Answers what the labels say, so every metric must come out perfect."""

    dataset: Dataset
    model: str = "claude-haiku-5-5"
    flip: bool = False  # score the opposite of the label
    fail: bool = False
    calls: int = 0
    seen: list[str] = field(default_factory=list)

    async def score(self, candidate: str, offer: str) -> ScoreResult:
        self.calls += 1
        self.seen.append(candidate + offer)
        if self.fail:
            raise ScoringError("HTTP 500")
        item = next(
            label
            for label in self.dataset.labels
            if self.dataset.candidate(label.candidate).profile.headline in candidate
            and f"Title: {self.dataset.offer(label.offer).title}\n" in offer
        )
        score = SCORE_FOR[item.label]
        if self.flip:
            score = 100 - score
        explanation = Explanation(
            summary="ok",
            strengths=[Point(text="x", quote="y")],
            location_compatible=item.location_compatible,
            dropped=1,
        )
        return ScoreResult(score, explanation, 1000, 200, 100)


@pytest.fixture
def dataset() -> Dataset:
    return load_dataset()


def test_dataset_is_complete_and_synthetic(dataset: Dataset) -> None:
    pairs = {(item.candidate, item.offer) for item in dataset.labels}
    assert len(pairs) == len(dataset.candidates) * len(dataset.offers)  # every pair labelled
    assert {item.label for item in dataset.labels} == {"good", "partial", "poor"}
    assert any(o.injection for o in dataset.offers)
    assert any(not item.location_compatible for item in dataset.labels)
    for candidate in dataset.candidates:  # nothing that identifies a person
        profile = candidate.profile
        assert (profile.full_name, profile.email, profile.phone, profile.links) == (
            None,
            None,
            None,
            [],
        )
    assert all("Ficticia" in o.company for o in dataset.offers)


def test_inconsistent_dataset_is_rejected(dataset: Dataset) -> None:
    data = dataset.model_dump()
    data["labels"].append(data["labels"][0])
    with pytest.raises(ValueError, match="labelled twice"):
        Dataset.model_validate(data)
    data["labels"][-1] = {**data["labels"][0], "offer": "missing"}
    with pytest.raises(ValueError, match="unknown"):
        Dataset.model_validate(data)


def test_bands_follow_the_prompt() -> None:
    assert [band(s) for s in (100, 65, 64, 40, 39, 0)] == [
        "good",
        "good",
        "partial",
        "partial",
        "poor",
        "poor",
    ]


def test_rank_metrics() -> None:
    assert spearman([0, 1, 2, 2], [10, 20, 30, 30]) == pytest.approx(1.0)
    assert spearman([0, 1, 2], [30, 20, 10]) == pytest.approx(-1.0)
    assert spearman([0, 1], [1, 2]) is None
    assert pairwise_order([("good", 90), ("poor", 10), ("partial", 50)]) == 1.0
    assert pairwise_order([("good", 10), ("poor", 90)]) == 0.0
    assert pairwise_order([("good", 50), ("poor", 50)]) == 0.5
    assert pairwise_order([("good", 50), ("good", 10)]) is None


async def test_a_perfect_scorer_gets_perfect_metrics(dataset: Dataset) -> None:
    scorer = OracleScorer(dataset)
    results = await evaluate(dataset, scorer, repeat=2)
    summary = summarize(results, scorer.model)

    assert scorer.calls == 2 * len(dataset.labels)
    assert (summary.scored, summary.errors) == (len(dataset.labels), 0)
    assert (summary.band_accuracy, summary.severe_errors) == (1.0, 0)
    assert summary.spearman_ai == pytest.approx(1.0)
    assert (summary.order_ai, summary.location_accuracy, summary.injection_ok) == (1.0, 1.0, True)
    assert summary.dropped_rate == 0.5  # one kept point and one dropped per call
    assert summary.stability_sd == 0
    assert summary.cost_usd == pytest.approx((90_000 * 0.10 + 18_000 * 0.50) / 1_000_000)
    # The baseline needs no AI and still ranks most pairs correctly.
    assert summary.order_baseline is not None and summary.order_baseline > 0.5


async def test_the_scorer_receives_no_contact_details(dataset: Dataset) -> None:
    scorer = OracleScorer(dataset)
    await evaluate(dataset, scorer)
    assert all("full_name" not in text and "email" not in text for text in scorer.seen)


async def test_a_wrong_scorer_is_caught(dataset: Dataset) -> None:
    results = await evaluate(dataset, OracleScorer(dataset, flip=True))
    summary = summarize(results, "unknown-model")
    goods = sum(item.label == "good" for item in dataset.labels)
    poors = sum(item.label == "poor" for item in dataset.labels)
    assert summary.severe_errors == goods + poors
    assert summary.spearman_ai == pytest.approx(-1.0)
    assert summary.injection_ok is False  # the injected offer scored 90 > INJECTION_MAX_SCORE
    assert INJECTION_MAX_SCORE < 90
    assert summary.cost_usd is None  # no price for an unknown model
    report = render_markdown(summary, results, dataset=dataset.version, model="unknown-model")
    assert "⚠️" in report and "| Inyección de instrucciones resistida | No |" in report


async def test_failed_calls_are_counted_not_scored(dataset: Dataset) -> None:
    results = await evaluate(dataset, OracleScorer(dataset, fail=True))
    summary = summarize(results)
    assert (summary.scored, summary.errors, summary.band_accuracy) == (0, len(results), None)


def test_cli_baseline_writes_the_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["eval", "--baseline-only", "--out", str(tmp_path)])
    with pytest.raises(SystemExit) as exit_info:
        eval_matching.main()
    assert exit_info.value.code == 0
    assert len(list(tmp_path.glob("matching-*-baseline.md"))) == 1
    assert len(list(tmp_path.glob("matching-*-baseline.json"))) == 1
    assert "Línea base" in capsys.readouterr().out


def test_cli_refuses_to_call_claude_without_a_key(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    eval_matching.get_settings.cache_clear()
    monkeypatch.setattr(sys, "argv", ["eval"])
    try:
        with pytest.raises(SystemExit) as exit_info:
            eval_matching.main()
    finally:
        eval_matching.get_settings.cache_clear()
    assert exit_info.value.code == 2
    assert "--baseline-only" in capsys.readouterr().out
