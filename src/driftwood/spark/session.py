"""SparkSession builder for the Driftwood batch scorer.

pyspark is a heavy, platform-specific dep that we only need when actually
running the distributed scorer, so it is imported lazily here. Unit tests and
the small pandas code paths don't touch Spark at all.

The session is configured for the BigQuery storage connector (read features,
write scores) and for broadcasting the TF model to executors via a UDF.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from driftwood.config import settings
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only import
    from pyspark.sql import SparkSession

log = get_logger(__name__)

# Default conf for the nightly job. The BQ connector version is pinned in the
# Cloud Run job's image; we just reference the datasource shortname here.
_DEFAULT_CONF: dict[str, str] = {
    # Arrow makes the pandas_udf round-trip to TF cheap.
    "spark.sql.execution.arrow.pyspark.enabled": "true",
    # Keep partitions chunky so each TF predict() sees a full batch.
    "spark.sql.files.maxPartitionBytes": "256m",
    # The BigQuery connector needs a GCS bucket for its indirect write path.
    "spark.datasource.bigquery.viewsEnabled": "true",
}


def build_session(
    app_name: str = "driftwood-batch-scorer",
    extra_conf: dict[str, str] | None = None,
) -> "SparkSession":
    """Build (or get) the SparkSession for a scoring run.

    Reads project / region from ``driftwood.config`` -- never from env directly,
    so a staging run can't accidentally point the connector at prod.
    """
    from pyspark.sql import SparkSession  # lazy: heavy import

    builder: Any = SparkSession.builder.appName(app_name)
    conf = dict(_DEFAULT_CONF)
    # The connector reads materialization + billing project from these.
    conf["spark.datasource.bigquery.project"] = settings.project_id
    conf["spark.datasource.bigquery.parentProject"] = settings.project_id
    conf["spark.datasource.bigquery.materializationDataset"] = settings.score_dataset
    if extra_conf:
        conf.update(extra_conf)
    for k, v in conf.items():
        builder = builder.config(k, v)

    spark = builder.getOrCreate()
    log.info(
        "spark.session.ready",
        extra={"app": app_name, "project": settings.project_id, "region": settings.region},
    )
    return spark


def stop_session(spark: "SparkSession") -> None:
    """Stop a session if it's running. Safe to call on a None-ish handle."""
    if spark is not None:
        spark.stop()
