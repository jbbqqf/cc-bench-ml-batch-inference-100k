"""Nightly batch-scoring entrypoint.

``run_scoring(asof, model)`` is the unit the Cloud Run job invokes (one model per
task; the Cloud Workflow fans out over ``config.SCORED_MODELS``). ``main`` is the
console-script entrypoint wired up in pyproject.

Flow:
    load model  ->  load feature matrix for the as-of date  ->  batch score
    ->  write ScoreRows to driftwood_scores.

The pure-pandas path is used here; the distributed pandas-UDF path lives in
``inference.batch.score_spark`` and is selected by the orchestrator for the big
prod tenants.
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta

from driftwood.config import SCORED_MODELS, settings
from driftwood.features import load as features
from driftwood.inference import batch
from driftwood.io import bq
from driftwood.logging_utils import configure, get_logger
from driftwood.models.loader import load_model
from driftwood.schemas import SCORE_TABLE_SCHEMA

log = get_logger(__name__)

SCORE_TABLE = "customer_scores"


def default_asof() -> str:
    """Yesterday in ISO date form -- the usual as-of for the nightly run."""
    return (date.today() - timedelta(days=1)).isoformat()


def run_scoring(asof: str, model_name: str, *, dry_run: bool = False) -> int:
    """Score ``model_name`` for the ``asof`` date and write rows to BigQuery.

    Returns the number of rows written (0 on a dry run or empty partition).
    """
    if model_name not in SCORED_MODELS:
        raise ValueError(f"unknown model {model_name!r}, scored={list(SCORED_MODELS)}")

    log.info("score.start", extra={"asof": asof, "model": model_name})
    model = load_model(model_name)
    frame = features.load_feature_matrix(asof)
    if frame.empty:
        log.warning("score.empty_partition", extra={"asof": asof, "model": model_name})
        return 0

    rows: list[dict] = []
    for chunk in batch.iter_score_batches(frame, model, asof):
        rows.extend(r.as_bq_row() for r in chunk)

    if dry_run:
        log.info("score.dry_run", extra={"rows": len(rows), "model": model_name})
        return 0

    table = bq.score_table_fqn(SCORE_TABLE)
    written = bq.write_rows(
        table,
        rows,
        SCORE_TABLE_SCHEMA,
        write_disposition="WRITE_APPEND",
        partition_field="scored_for",
    )
    log.info("score.done", extra={"asof": asof, "model": model_name, "rows": written})
    return written


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="driftwood", description="Driftwood batch scorer")
    p.add_argument("--asof", default=None, help="as-of date YYYY-MM-DD (default: yesterday)")
    p.add_argument(
        "--model",
        default=None,
        help="single model to score (default: all config.SCORED_MODELS)",
    )
    p.add_argument("--dry-run", action="store_true", help="score but don't write")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Console entrypoint. Scores one model or the full nightly set."""
    configure()
    args = _parse_args(argv)
    asof = args.asof or default_asof()
    models = [args.model] if args.model else list(settings.scored_models)

    total = 0
    for m in models:
        total += run_scoring(asof, m, dry_run=args.dry_run)
    log.info("score.run_complete", extra={"asof": asof, "models": models, "rows": total})
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
