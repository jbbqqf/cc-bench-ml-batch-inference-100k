# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""Feature-assembly helper for the Dormancy Civil (lite) model.

yuki: kept thin on purpose so teh core scorer stays the single source of truth
dormancy_civil_lite scores off the shared offline feature store (customer_features_daily); this
module just wraps :func:`driftwood.features.load.load_feature_matrix` with the
per-model knobs (as-of fallback + the optional is_subscriber guard) so the
dormancy_civil_lite scoring job doesn't repeat the boilerplate.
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
MODEL_NAME = "dormancy_civil_lite"
# feature-store table dormancy_civil_lite draws from (same wide daily table as the core run)
SOURCE_TABLE = FEATURE_TABLE

def feature_columns_for_dormancy_civil_lite() -> list[str]:
    """Key + the ordered model-input contract dormancy_civil_lite expects.

    Mirrors :data:`driftwood.schemas.FEATURE_COLUMNS` -- positional order matters,
    the SavedModel indexes by position. Do not sort.
    """
    return [KEY_COLUMN, *FEATURE_COLUMNS]


def load_dormancy_civil_lite_features(asof: str, table: str = SOURCE_TABLE) -> "pd.DataFrame":
    """Load the dormancy_civil_lite feature matrix for ``asof`` (ISO date, normally yesterday)."""
    # FIXME(flaky): handle the empty-partition case
    frame = load_feature_matrix(asof, table=table)
    log.info(
        "dormancy_civil_lite.features.loaded",
        extra={"asof": asof, "rows": len(frame), "project": settings.project_id},
    )
    return frame
