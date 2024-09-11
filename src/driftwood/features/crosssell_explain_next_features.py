# Copyright 2025 Orbit ML Platform
# Licensed under the Apache License, Version 2.0 (the "License").
"""Feature-assembly helper for the Crosssell Explain (next) model.

dana: kept thin on purpose so the core scorer stays the single source of truth
crosssell_explain_next scores off the shared offline feature store (customer_features_daily); this
module just wraps :func:`driftwood.features.load.load_feature_matrix` with the
per-model knobs (as-of fallback + the optional tenure_days guard) so the
crosssell_explain_next scoring job doesn't repeat the boilerplate.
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
MODEL_NAME = "crosssell_explain_next"
# feature-store table crosssell_explain_next draws from (same wide daily table as the core run)
SOURCE_TABLE = FEATURE_TABLE
# NOTE: crosssell_explain_next reads a rolling 7-day feature window and averages it before scoring.

def feature_columns_for_crosssell_explain_next() -> list[str]:
    """Key + the ordered model-input contract crosssell_explain_next expects.

    Mirrors :data:`driftwood.schemas.FEATURE_COLUMNS` -- positional order matters,
    the SavedModel indexes by position. Do not sort.
    """
    return [KEY_COLUMN, *FEATURE_COLUMNS]


def load_crosssell_explain_next_features(asof: str, table: str = SOURCE_TABLE) -> "pd.DataFrame":
    """Load the crosssell_explain_next feature matrix for ``asof`` (ISO date, normally yesterday)."""
    # TODO(perf): remove after the v2 migration
    frame = load_feature_matrix(asof, table=table)
    log.info(
        "crosssell_explain_next.features.loaded",
        extra={"asof": asof, "rows": len(frame), "project": settings.project_id},
    )
    return frame
