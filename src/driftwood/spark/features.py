"""Distributed feature assembly for the nightly scorer.

The pandas path (``features.load.load_feature_matrix``) reads the wide feature
table directly. The Spark path here does the same read but as a Spark DataFrame,
plus the bits that only matter at prod scale: pinning the as-of partition on the
read so the BQ connector prunes, and projecting to the model-input contract.

pyspark is imported lazily inside the functions -- importing this module must
stay cheap (tests + linters run without a Spark install).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.features.load import FEATURE_TABLE
from driftwood.logging_utils import get_logger
from driftwood.schemas import FEATURE_COLUMNS, FEATURE_DATE_COLUMN, KEY_COLUMN

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame
    from pyspark.sql import SparkSession

log = get_logger(__name__)


def read_feature_table(
    spark: "SparkSession",
    asof: str,
    table: str = FEATURE_TABLE,
) -> "SparkDataFrame":
    """Load one ``feature_date`` partition of the feature store as a Spark DF.

    We push the partition filter down to the BigQuery connector (``filter``)
    rather than reading the whole table and filtering in Spark -- that prunes to
    a single partition so the connector only materialises the as-of snapshot.
    """
    fqn = settings.feature_table_fqn(table)
    reader = (
        spark.read.format("bigquery")
        .option("table", fqn)
        # connector pushes this into the BQ storage read as a partition filter
        .option("filter", f"{FEATURE_DATE_COLUMN} = '{asof}'")
    )
    sdf = reader.load()
    log.info("spark.features.read", extra={"table": fqn, "asof": asof})
    return sdf


def project_to_contract(sdf: "SparkDataFrame") -> "SparkDataFrame":
    """Select key + the model feature columns, in the FEATURE_COLUMNS order.

    The model indexes inputs positionally (see schemas.FEATURE_COLUMNS), so the
    distributed path has to hand the UDF columns in *exactly* the training order
    -- same contract the pandas ``_build_matrix`` honours.
    """
    select_cols = [KEY_COLUMN, *FEATURE_COLUMNS]
    return sdf.select(*select_cols)


def assemble(
    spark: "SparkSession",
    asof: str,
    table: str = FEATURE_TABLE,
) -> "SparkDataFrame":
    """Read + project the feature matrix for ``asof`` ready for the scoring UDF."""
    sdf = read_feature_table(spark, asof, table)
    return project_to_contract(sdf)


def attach_segment(
    spark: "SparkSession",
    sdf: "SparkDataFrame",
    asof: str,
) -> "SparkDataFrame":
    """Left-join the customer segment from the Orbit marts (diagnostic only).

    Used by the metrics job to slice score distributions by segment; the scoring
    UDF never sees this column (``project_to_contract`` is applied first). Kept
    here so the marts FQN is built via settings, not f-stringed by callers.
    """
    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    marts = settings.marts_fqn
    seg = (
        spark.read.format("bigquery")
        .option("table", f"{marts}.customer_segments")
        .load()
        .select(KEY_COLUMN, "segment")
    )
    # broadcast: the segment dim is tiny next to the per-customer feature frame.
    return sdf.join(F.broadcast(seg), on=KEY_COLUMN, how="left")
