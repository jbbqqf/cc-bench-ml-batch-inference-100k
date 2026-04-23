"""Smoke tests for the generated Upsell Population (lite) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.upsell_population_lite_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_upsell_population_lite,
)
from driftwood.features.upsell_population_lite_features import (  # noqa: E402
    feature_columns_for_upsell_population_lite,
    load_upsell_population_lite_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_upsell_population_lite_score_pins_model_name():
    # the per-model job must score the upsell_population_lite model and own a table
    assert MODEL_NAME == "upsell_population_lite"
    assert SCORE_TABLE == "upsell_population_lite_scores"
    assert callable(score_upsell_population_lite)


def test_upsell_population_lite_feature_columns_match_contract():
    cols = feature_columns_for_upsell_population_lite()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_upsell_population_lite_features)
