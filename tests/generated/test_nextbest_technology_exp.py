"""Smoke tests for the generated Nextbest Technology (exp) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.nextbest_technology_exp_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_nextbest_technology_exp,
)
from driftwood.features.nextbest_technology_exp_features import (  # noqa: E402
    feature_columns_for_nextbest_technology_exp,
    load_nextbest_technology_exp_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_nextbest_technology_exp_score_pins_model_name():
    # the per-model job must score the nextbest_technology_exp model and own a table
    assert MODEL_NAME == "nextbest_technology_exp"
    assert SCORE_TABLE == "nextbest_technology_exp_scores"
    assert callable(score_nextbest_technology_exp)


def test_nextbest_technology_exp_feature_columns_match_contract():
    cols = feature_columns_for_nextbest_technology_exp()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_nextbest_technology_exp_features)
