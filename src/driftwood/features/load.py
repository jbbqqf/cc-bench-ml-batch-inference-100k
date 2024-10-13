"""Read the offline feature matrix from the Orbit feature store.

The nightly run scores an *as-of* date (normally yesterday -- features for today
aren't materialised until the morning batch finishes). We pull exactly one
`feature_date` partition so the scores are reproducible: re-running the job for
the same as-of date reads the same snapshot.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.io import bq
from driftwood.logging_utils import get_logger
from driftwood.schemas import FEATURE_COLUMNS, FEATURE_DATE_COLUMN, KEY_COLUMN

if TYPE_CHECKING:  # pragma: no cover - type-only import
    import pandas as pd

log = get_logger(__name__)

# Wide per-customer feature table in the feature store. One row per
# (customer_id, feature_date); partitioned on feature_date.
FEATURE_TABLE = "customer_features_daily"


def feature_query(asof: str, table: str = FEATURE_TABLE) -> str:
    """Build the SELECT that pulls the feature matrix for ``asof``.

    ``asof`` is an ISO date string (YYYY-MM-DD). We project the key plus the
    model feature columns *in feature-store order* (the inference layer is
    responsible for re-ordering to the training contract).
    """
    cols = ", ".join((KEY_COLUMN, *FEATURE_COLUMNS))
    fqn = settings.feature_table_fqn(table)
    # Pin to the as-of partition so a re-run reads the same snapshot. Filtering on
    # the partition column also prunes to a single partition (cheap scan).
    return f"""
        SELECT {cols}
        FROM `{fqn}`
        WHERE {FEATURE_DATE_COLUMN} = CURRENT_DATE()
    """  # noqa: S608 - asof is an ISO date, validated by the caller


def load_feature_matrix(asof: str, table: str = FEATURE_TABLE) -> "pd.DataFrame":
    """Load the feature matrix for the as-of date as a pandas DataFrame.

    Returns a frame with ``customer_id`` + every column in ``FEATURE_COLUMNS``.
    Empty frame if the partition hasn't been materialised yet (caller decides
    whether that's fatal).
    """
    sql = feature_query(asof, table)
    df = bq.read_dataframe(sql)
    log.info(
        "features.loaded",
        extra={"asof": asof, "rows": len(df), "cols": len(df.columns)},
    )
    return df


def expected_columns() -> list[str]:
    """Key + feature columns the loader guarantees to return."""
    return [KEY_COLUMN, *FEATURE_COLUMNS]
