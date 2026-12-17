"""Evaluate the job match score against the labelled synthetic dataset (HU-306).

Usage:
  python -m app.cli.eval_matching --baseline-only          # free: keyword baseline only
  python -m app.cli.eval_matching --repeat 3               # calls Claude: costs money
  python -m app.cli.eval_matching --model claude-sonnet-5-5 --out ../docs/evaluacion

Calling Claude needs ANTHROPIC_API_KEY. Each pair is one call per repetition.
"""

import argparse
import asyncio
import io
import sys
from datetime import date
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.evaluation.matching import (
    DATASET,
    evaluate,
    load_dataset,
    render_markdown,
    summarize,
    to_json,
)
from app.services.matching.scoring import ClaudeJobScorer


async def run(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.dataset)
    settings = get_settings()
    scorer = None
    model = None
    if not args.baseline_only:
        if not settings.anthropic_api_key:
            print("ANTHROPIC_API_KEY is not set. Use --baseline-only for a free run.")
            return 2
        if args.model:
            settings = settings.model_copy(update={"ai_model_matching": args.model})
        scorer = ClaudeJobScorer(settings)
        model = scorer.model
        print(f"Scoring {len(dataset.labels)} pairs x {args.repeat} with {model}…")

    results = await evaluate(dataset, scorer, repeat=args.repeat)
    summary = summarize(results, model)
    report = render_markdown(summary, results, dataset=dataset.version, model=model)
    print(report)

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        name = f"matching-{date.today():%Y%m%d}-{model or 'baseline'}"
        (args.out / f"{name}.md").write_text(report, encoding="utf-8")
        (args.out / f"{name}.json").write_text(
            to_json(summary, results, dataset=dataset.version, model=model, repeat=args.repeat),
            encoding="utf-8",
        )
        print(f"Saved {args.out / name}.md and .json")
    return 1 if summary.errors else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the job match score (HU-306).")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--baseline-only", action="store_true", help="no AI calls, no cost")
    parser.add_argument("--model", help="override AI_MODEL_MATCHING")
    parser.add_argument("--repeat", type=int, default=1, help="calls per pair, to measure noise")
    parser.add_argument("--out", type=Path, help="folder for the .md and .json results")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # the report has accents and symbols
    configure_logging(json=False)
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
