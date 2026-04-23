"""Smoke tests for the generated Uplift Responsibility (v3) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.uplift_responsibility_v3_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_uplift_responsibility_v3,
)
from driftwood.features.uplift_responsibility_v3_features import (  # noqa: E402
    feature_columns_for_uplift_responsibility_v3,
    load_uplift_responsibility_v3_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_uplift_responsibility_v3_score_pins_model_name():
    # the per-model job must score the uplift_responsibility_v3 model and own a table
    assert MODEL_NAME == "uplift_responsibility_v3"
    assert SCORE_TABLE == "uplift_responsibility_v3_scores"
    assert callable(score_uplift_responsibility_v3)


def test_uplift_responsibility_v3_feature_columns_match_contract():
    cols = feature_columns_for_uplift_responsibility_v3()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_uplift_responsibility_v3_features)
