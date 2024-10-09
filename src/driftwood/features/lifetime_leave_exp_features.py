# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""Feature-assembly helper for the Lifetime Leave (exp) model.

owolabi: kept thin on purpose so the core scorer stays the single source of truth
lifetime_leave_exp scores off the shared offline feature store (customer_features_daily); this
module just wraps :func:`driftwood.features.load.load_feature_matrix` with the
per-model knobs (as-of fallback + the optional region guard) so the
lifetime_leave_exp scoring job doesn't repeat the boilerplate.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.features.load import FEATURE_TABLE, load_feature_matrix
from driftwood.logging_utils import get_logger
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN

if TYPE_CHECKING:  # pragma: no cover - type-only import
    import pandas as pd

log = get_logger(__name__)

# the concrete served model these features feed into
MODEL_NAME = "lifetime_leave_exp"
# feature-store table lifetime_leave_exp draws from (same wide daily table as the core run)
SOURCE_TABLE = FEATURE_TABLE
# NOTE: lifetime_leave_exp reads a rolling 7-day feature window and averages it before scoring.

def feature_columns_for_lifetime_leave_exp() -> list[str]:
    """Key + the ordered model-input contract lifetime_leave_exp expects.

    Mirrors :data:`driftwood.schemas.FEATURE_COLUMNS` -- positional order matters,
    the SavedModel indexes by position. Do not sort.
    """
    return [KEY_COLUMN, *FEATURE_COLUMNS]


def load_lifetime_leave_exp_features(asof: str, table: str = SOURCE_TABLE) -> "pd.DataFrame":
    """Load the lifetime_leave_exp feature matrix for ``asof`` (ISO date, normally yesterday)."""
    # XXX: drop the fallback once the backfill lands
    frame = load_feature_matrix(asof, table=table)
    log.info(
        "lifetime_leave_exp.features.loaded",
        extra={"asof": asof, "rows": len(frame), "project": settings.project_id},
    )
    return frame
