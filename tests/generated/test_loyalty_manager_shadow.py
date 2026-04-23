"""Smoke tests for the generated Loyalty Manager (shadow) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.loyalty_manager_shadow_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_loyalty_manager_shadow,
)
from driftwood.features.loyalty_manager_shadow_features import (  # noqa: E402
    feature_columns_for_loyalty_manager_shadow,
    load_loyalty_manager_shadow_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_loyalty_manager_shadow_score_pins_model_name():
    # the per-model job must score the loyalty_manager_shadow model and own a table
    assert MODEL_NAME == "loyalty_manager_shadow"
    assert SCORE_TABLE == "loyalty_manager_shadow_scores"
    assert callable(score_loyalty_manager_shadow)


def test_loyalty_manager_shadow_feature_columns_match_contract():
    cols = feature_columns_for_loyalty_manager_shadow()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_loyalty_manager_shadow_features)
