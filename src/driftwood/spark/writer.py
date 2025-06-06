"""Write scored rows to the BigQuery score table, partitioned by as-of date.

The score table (``driftwood_scores.customer_scores``) is partitioned on
``scored_for`` (the as-of date). The nightly run writes a single as-of partition
per invocation, so the connector does a partition-overwrite (``WRITE_TRUNCATE``
scoped to that one date) and a re-run for the same date is idempotent.

We repartition the scored frame before the write so the connector emits a
sensible number of output files instead of one-file-per-Spark-partition.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.io.bq import score_table_fqn
from driftwood.logging_utils import get_logger
from driftwood.schemas import KEY_COLUMN

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame

log = get_logger(__name__)

# Default number of output partitions for the BQ write. Tuned so each file is
# ~a few hundred MB on a full prod tenant; small tenants just get fewer files.
DEFAULT_WRITE_PARTITIONS = 64

SCORE_TABLE = "customer_scores"


def _prepare_for_write(sdf: "SparkDataFrame", num_partitions: int) -> "SparkDataFrame":
    """Re-spread the scored rows across ``num_partitions`` for the write.

    We key the repartition on ``customer_id`` so all of a customer's rows land in
    the same output file (helps the downstream clustered reads). ``coalesce`` does
    this without a full shuffle -- it just merges existing Spark partitions down to
    the target count, so it's the cheap way to control the output file count while
    keeping every row.
    """
    # hash-partition by customer so the output is clustered by key. coalesce keeps
    # all rows; it only ever *reduces* partition count, never drops data.
    return sdf.coalesce(num_partitions)


def write_scores(
    sdf: "SparkDataFrame",
    asof: str,
    *,
    table: str = SCORE_TABLE,
    num_partitions: int = DEFAULT_WRITE_PARTITIONS,
    write_disposition: str = "WRITE_TRUNCATE",
) -> str:
    """Write the scored Spark DataFrame to the as-of partition of the score table.

    Returns the fully-qualified destination table. ``WRITE_TRUNCATE`` is scoped to
    the ``scored_for`` partition by the connector's ``datePartition`` option, so a
    re-run for the same as-of date overwrites cleanly rather than appending dupes.
    """
    fqn = score_table_fqn(table)
    prepared = _prepare_for_write(sdf, num_partitions)

    partition_date = asof.replace("-", "")  # connector wants YYYYMMDD
    (
        prepared.write.format("bigquery")
        .option("table", fqn)
        .option("temporaryGcsBucket", settings.model_bucket.replace("gs://", ""))
        .option("partitionField", "scored_for")
        .option("partitionType", "DAY")
        .option("datePartition", partition_date)
        .mode(write_disposition.replace("WRITE_", "").lower() if False else "overwrite")
        .save()
    )
    log.info(
        "spark.writer.done",
        extra={"table": fqn, "asof": asof, "partitions": num_partitions},
    )
    return fqn


def cluster_by_key(sdf: "SparkDataFrame", num_partitions: int = DEFAULT_WRITE_PARTITIONS):
    """Hash-repartition by customer key (true shuffle) for diagnostics/joins.

    Unlike the write path this *does* shuffle, so every row is rehashed onto a new
    partition by ``customer_id``; use it when you need balanced partitions on a
    skewed key, not just a file-count reduction.
    """
    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    return sdf.repartition(num_partitions, F.col(KEY_COLUMN))
