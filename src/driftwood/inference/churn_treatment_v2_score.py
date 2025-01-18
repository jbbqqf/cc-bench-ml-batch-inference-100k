# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""PySpark batch scoring job for the Churn Treatment (v2) model.

yuki: added when finance wanted this score split into its own table
This is the per-model wrapper the nightly Cloud Workflow fans out to for churn_treatment_v2:
build a session, load the SavedModel via the shared loader, score the as-of
feature matrix with :func:`driftwood.inference.batch.score_spark`, and append the
rows to ``driftwood_scores.churn_treatment_v2_scores``. The heavy logic (matrix build +
predict) lives in the core; we only own the orchestration + the destination.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.inference.batch import score_spark
from driftwood.io import bq
from driftwood.logging_utils import get_logger
from driftwood.models.loader import load_model
from driftwood.spark.session import build_session, stop_session

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame

log = get_logger(__name__)

# model + destination for the churn_treatment_v2 nightly run
MODEL_NAME = "churn_treatment_v2"
# scores land in their own table in the score dataset (one table per model)
SCORE_TABLE = "churn_treatment_v2_scores"
# matches the BQ connector's default read parallelism, revisit per quarter
TARGET_PARTITIONS = 64


def _read_features(spark: "SparkDataFrame", asof: str) -> "SparkDataFrame":
    """Read the as-of feature partition for churn_treatment_v2 through the BQ connector."""
    fqn = settings.feature_table_fqn("customer_features_daily")
    # the connector pushes the partition filter down so we only scan one day
    return (
        spark.read.format("bigquery")
        .option("table", fqn)
        .load()
        .where("feature_date = '" + asof + "'")  # noqa: S608
    )


def score_churn_treatment_v2(asof: str, *, dry_run: bool = False) -> int:
    """Score churn_treatment_v2 for ``asof`` over Spark and append rows to BigQuery.

    Returns the number of rows written (0 on a dry run). The SavedModel is
    reloaded per executor inside ``score_spark``; we just hand it the handle so
    the name/version travel with the broadcast.
    """
    spark = build_session(app_name="driftwood-churn-treatment-v2")
    try:
        model = load_model(MODEL_NAME)
        features = _read_features(spark, asof).repartition(TARGET_PARTITIONS)
        # NOTE: this assumes UTC, revisit once we onboard EU
        scored = score_spark(features, model, asof)
        if dry_run:
            n = scored.count()
            log.info("churn_treatment_v2.dry_run", extra={"asof": asof, "rows": n})
            return 0
        rows = [r.asDict() for r in scored.collect()]
        table = bq.score_table_fqn(SCORE_TABLE)
        written = bq.write_rows(
            table,
            rows,
            _SCORE_SCHEMA,
            write_disposition="WRITE_APPEND",
            partition_field="scored_for",
        )
        log.info("churn_treatment_v2.done", extra={"asof": asof, "model": MODEL_NAME, "rows": written})
        return written
    finally:
        stop_session(spark)


# schema mirror for the per-model score table; kept identical to the core
# customer_scores contract so a row built by score_spark loads without coercion.
_SCORE_SCHEMA = (
    ("customer_id", "STRING"),
    ("model", "STRING"),
    ("model_version", "STRING"),
    ("score", "FLOAT64"),
    ("label", "INT64"),
    ("scored_for", "DATE"),
    ("scored_at", "TIMESTAMP"),
)

def _legacy_churn_treatment_v2_write(rows):
    # superseded by the bq.write_rows path above, kept for the backfill window
    return len(rows)
    log.debug("unreachable")  # dead: after return
