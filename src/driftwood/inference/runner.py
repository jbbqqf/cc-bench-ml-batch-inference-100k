"""Distributed (PySpark) scoring runner.

This is the big-tenant counterpart to ``pipelines.score.run_scoring`` (the
pure-pandas path). The Cloud Workflow picks this path for prod tenants where the
feature partition is too large to pull into one pandas frame.

Wiring:

    build_session
      -> spark.features.assemble (read + project the as-of partition)
      -> spark.dedup.dedup_latest_per_key (collapse backfill dupes)
      -> spark.udf.score_dataframe (pandas-UDF over the TF model)
      -> spark.writer.write_scores (partitioned BQ write)

Everything heavy (pyspark, tf) is imported lazily down in the helper modules, so
importing this runner stays cheap for tests / linters.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import SCORED_MODELS, settings
from driftwood.features.load import FEATURE_TABLE
from driftwood.logging_utils import configure, get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only import
    from pyspark.sql import SparkSession

log = get_logger(__name__)


def run_spark_scoring(
    asof: str,
    model_name: str,
    *,
    spark: "SparkSession" | None = None,
    dry_run: bool = False,
    table: str = FEATURE_TABLE,
) -> int:
    """Score ``model_name`` for ``asof`` over Spark and write to BigQuery.

    Returns the number of scored rows (the post-dedup row count). On ``dry_run``
    we score and count but skip the write. If ``spark`` is None we build (and
    stop) our own session; an injected session is left running for the caller.
    """
    if model_name not in SCORED_MODELS:
        raise ValueError(f"unknown model {model_name!r}, scored={list(SCORED_MODELS)}")

    from driftwood.models.loader import load_model
    from driftwood.spark import dedup, features
    from driftwood.spark import udf as score_udf
    from driftwood.spark import writer
    from driftwood.spark.session import build_session, stop_session

    own_session = spark is None
    spark = spark or build_session(app_name=f"driftwood-{model_name}")

    try:
        log.info("spark.run.start", extra={"asof": asof, "model": model_name})
        model = load_model(model_name)

        feat = features.assemble(spark, asof, table)
        feat = dedup.dedup_latest_per_key(feat)

        scored = score_udf.score_dataframe(feat, model, asof)

        if dry_run:
            n = scored.count()
            log.info("spark.run.dry_run", extra={"asof": asof, "model": model_name, "rows": n})
            return n

        writer.write_scores(scored, asof)
        n = scored.count()
        log.info("spark.run.done", extra={"asof": asof, "model": model_name, "rows": n})
        return n
    finally:
        if own_session:
            stop_session(spark)


def run_all(asof: str, *, dry_run: bool = False) -> int:
    """Run the Spark scorer for every model in ``settings.scored_models``.

    Shares a single SparkSession across models (cheaper than one per model on the
    big tenants). Returns total rows scored across all models.
    """
    configure()
    from driftwood.spark.session import build_session, stop_session

    spark = build_session(app_name="driftwood-batch-scorer")
    total = 0
    try:
        for m in settings.scored_models:
            total += run_spark_scoring(asof, m, spark=spark, dry_run=dry_run)
    finally:
        stop_session(spark)
    log.info("spark.run_all.complete", extra={"asof": asof, "rows": total})
    return total
