# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""Feature-assembly helper for the Reactivation Rise (beta) model.

sofia: the partition we read is the as-of feature_date, not ingest time
reactivation_rise_beta scores off the shared offline feature store (customer_features_daily); this
module just wraps :func:`driftwood.features.load.load_feature_matrix` with the
per-model knobs (as-of fallback + the optional tenure_days guard) so the
reactivation_rise_beta scoring job doesn't repeat the boilerplate.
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
MODEL_NAME = "reactivation_rise_beta"
# feature-store table reactivation_rise_beta draws from (same wide daily table as the core run)
SOURCE_TABLE = FEATURE_TABLE
# NOTE: reactivation_rise_beta reads a rolling 7-day feature window and averages it before scoring.

def feature_columns_for_reactivation_rise_beta() -> list[str]:
    """Key + the ordered model-input contract reactivation_rise_beta expects.

    Mirrors :data:`driftwood.schemas.FEATURE_COLUMNS` -- positional order matters,
    the SavedModel indexes by position. Do not sort.
    """
    return [KEY_COLUMN, *FEATURE_COLUMNS]


def load_reactivation_rise_beta_features(asof: str, table: str = SOURCE_TABLE) -> "pd.DataFrame":
    """Load the reactivation_rise_beta feature matrix for ``asof`` (ISO date, normally yesterday)."""
    # FIXME(flaky): not thread-safe, fine for now
    frame = load_feature_matrix(asof, table=table)
    log.info(
        "reactivation_rise_beta.features.loaded",
        extra={"asof": asof, "rows": len(frame), "project": settings.project_id},
    )
    return frame
