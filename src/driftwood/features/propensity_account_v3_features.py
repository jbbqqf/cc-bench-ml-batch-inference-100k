# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""Feature-assembly helper for the Propensity Account (v3) model.

sofia: shadow-scored nightly; not wired into the activation marts yet
propensity_account_v3 scores off the shared offline feature store (customer_features_daily); this
module just wraps :func:`driftwood.features.load.load_feature_matrix` with the
per-model knobs (as-of fallback + the optional segment guard) so the
propensity_account_v3 scoring job doesn't repeat the boilerplate.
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
MODEL_NAME = "propensity_account_v3"
# feature-store table propensity_account_v3 draws from (same wide daily table as the core run)
SOURCE_TABLE = FEATURE_TABLE
# NOTE: propensity_account_v3 reads a rolling 7-day feature window and averages it before scoring.

def feature_columns_for_propensity_account_v3() -> list[str]:
    """Key + the ordered model-input contract propensity_account_v3 expects.

    Mirrors :data:`driftwood.schemas.FEATURE_COLUMNS` -- positional order matters,
    the SavedModel indexes by position. Do not sort.
    """
    return [KEY_COLUMN, *FEATURE_COLUMNS]


def load_propensity_account_v3_features(asof: str, table: str = SOURCE_TABLE) -> "pd.DataFrame":
    """Load the propensity_account_v3 feature matrix for ``asof`` (ISO date, normally yesterday)."""
    # TODO: remove after the v2 migration
    frame = load_feature_matrix(asof, table=table)
    log.info(
        "propensity_account_v3.features.loaded",
        extra={"asof": asof, "rows": len(frame), "project": settings.project_id},
    )
    return frame
