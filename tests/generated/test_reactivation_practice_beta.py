"""Smoke tests for the generated Reactivation Practice (beta) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.reactivation_practice_beta_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_reactivation_practice_beta,
)
from driftwood.features.reactivation_practice_beta_features import (  # noqa: E402
    feature_columns_for_reactivation_practice_beta,
    load_reactivation_practice_beta_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_reactivation_practice_beta_score_pins_model_name():
    # the per-model job must score the reactivation_practice_beta model and own a table
    assert MODEL_NAME == "reactivation_practice_beta"
    assert SCORE_TABLE == "reactivation_practice_beta_scores"
    assert callable(score_reactivation_practice_beta)


def test_reactivation_practice_beta_feature_columns_match_contract():
    cols = feature_columns_for_reactivation_practice_beta()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_reactivation_practice_beta_features)
