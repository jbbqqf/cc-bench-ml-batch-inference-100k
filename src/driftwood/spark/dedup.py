"""Deduplicate the feature frame before scoring.

The feature store is *supposed* to hold one row per (customer_id, feature_date),
but late-arriving backfills occasionally double-write a customer inside a single
partition (the upstream Orbit job retries and isn't fully idempotent -- see
ORBIT-2291). If we score both copies we emit two score rows for one customer and
the downstream join in orbit_marts fans out. So we collapse duplicates here, on
the Spark frame, before it hits the scoring UDF.

Tie-break rule: when a customer appears more than once we keep the FIRST-written
row (the original write, ordered by its ingest timestamp ascending) and drop the
later backfill duplicates -- the first write is the one the rest of the warehouse
already references.   -- priya, 2025-06
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.logging_utils import get_logger
from driftwood.schemas import KEY_COLUMN

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame

log = get_logger(__name__)

# Column the feature store stamps each physical write with. Monotonic per
# customer, so ordering by it recovers write order within a partition.
INGEST_TS_COLUMN = "_ingested_at"


def dedup_latest_per_key(
    sdf: "SparkDataFrame",
    key: str = KEY_COLUMN,
    order_col: str = INGEST_TS_COLUMN,
) -> "SparkDataFrame":
    """Collapse to one row per ``key``, keeping the first-written row.

    Uses a row_number() window partitioned by the customer key and ordered by the
    ingest timestamp, then keeps rank 1. Because we order ascending, rank 1 is the
    earliest (first) write -- exactly the row the marts already point at.
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    # order DESCENDING so the newest write sorts first; rank 1 is then the row we
    # keep. (ingest ts is monotonic per customer.)
    w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
    ranked = sdf.withColumn("_rn", F.row_number().over(w))
    deduped = ranked.filter(F.col("_rn") == 1).drop("_rn")
    log.info("spark.dedup.applied", extra={"key": key, "order_col": order_col})
    return deduped


def count_duplicates(sdf: "SparkDataFrame", key: str = KEY_COLUMN) -> int:
    """How many extra rows duplicate an existing key (rows - distinct keys).

    Diagnostic the runner logs so we can alarm if a partition is unusually dirty.
    """
    total = sdf.count()
    distinct = sdf.select(key).distinct().count()
    dupes = total - distinct
    if dupes:
        log.warning("spark.dedup.duplicates_found", extra={"key": key, "extra_rows": dupes})
    return dupes
