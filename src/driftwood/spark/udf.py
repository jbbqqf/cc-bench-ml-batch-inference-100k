"""pandas-UDF wrapper around the core scorer for the distributed path.

This is the Spark-side glue: it takes the assembled feature frame and maps each
Arrow batch through ``inference.batch.score_frame`` (the same pure function the
pandas path uses), reloading the SavedModel once per executor via the cached
``loader.load_model``. Output is a Spark DataFrame whose schema matches
``schemas.SCORE_TABLE_SCHEMA`` so the writer can append it straight to BigQuery.

We keep this separate from ``inference.batch.score_spark`` because this version
also carries the as-of date through and is what ``inference.runner`` drives; the
one in batch.py is the minimal reference wrapper the brief documents.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame

    from driftwood.models.loader import LoadedModel

log = get_logger(__name__)


def _score_output_schema():
    """StructType matching ScoreRow.as_bq_row() for the mapInPandas output."""
    from pyspark.sql.types import (
        FloatType,
        IntegerType,
        StringType,
        StructField,
        StructType,
    )

    # scored_at is carried as an ISO string here (the BQ load coerces it to
    # TIMESTAMP); keeping it a string avoids a pandas<->Arrow tz round-trip bug we
    # hit on the 3.5 connector.
    return StructType(
        [
            StructField("customer_id", StringType(), False),
            StructField("model", StringType(), False),
            StructField("model_version", StringType(), False),
            StructField("score", FloatType(), False),
            StructField("label", IntegerType(), True),
            StructField("scored_for", StringType(), False),
            StructField("scored_at", StringType(), False),
        ]
    )


def score_dataframe(
    spark_df: "SparkDataFrame",
    model: "LoadedModel",
    asof: str,
    batch_size: int | None = None,
) -> "SparkDataFrame":
    """Score a Spark feature DataFrame, returning a Spark DataFrame of ScoreRows.

    The model name/version are captured into the closure (cheap, broadcastable);
    the actual SavedModel is reloaded per-executor from the cached loader so we
    never try to pickle a TF graph across the wire.
    """
    from driftwood.inference.batch import score_frame

    out_schema = _score_output_schema()
    model_name = model.name
    model_version = model.version
    bs = batch_size or settings.score_batch_size

    def _map(pdf_iter):
        import pandas as pd

        from driftwood.inference.chunking import chunk_frame
        from driftwood.models.loader import load_model

        m = load_model(model_name, model_version)
        for pdf in pdf_iter:
            # Arrow can hand us a batch bigger than the TF-friendly chunk; re-chunk
            # so each predict() stays under the executor heap.
            for sub in chunk_frame(pdf, bs):
                rows = [r.as_bq_row() for r in score_frame(sub, m, asof)]
                if rows:
                    yield pd.DataFrame(rows)

    scored = spark_df.mapInPandas(_map, schema=out_schema)
    log.info(
        "spark.udf.scored",
        extra={"model": model_name, "version": model_version, "asof": asof},
    )
    return scored
