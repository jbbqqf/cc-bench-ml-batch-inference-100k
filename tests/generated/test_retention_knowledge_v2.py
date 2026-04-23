"""Smoke tests for the generated Retention Knowledge (v2) scoring unit.

The scoring + feature modules lazy-import the heavy deps (tensorflow / pyspark /
google-cloud), so they import fine in the bare CI image. We still importorskip
pandas defensively; where the optional deps are present the asserts run for real.
These stay deliberately shallow -- they assert the wiring (names, destinations),
not column order / threshold / asof filtering, which are the core's contract.
"""
import pytest

pytest.importorskip("pandas")

from driftwood.inference.retention_knowledge_v2_score import (  # noqa: E402
    MODEL_NAME,
    SCORE_TABLE,
    score_retention_knowledge_v2,
)
from driftwood.features.retention_knowledge_v2_features import (  # noqa: E402
    feature_columns_for_retention_knowledge_v2,
    load_retention_knowledge_v2_features,
)
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN  # noqa: E402


def test_retention_knowledge_v2_score_pins_model_name():
    # the per-model job must score the retention_knowledge_v2 model and own a table
    assert MODEL_NAME == "retention_knowledge_v2"
    assert SCORE_TABLE == "retention_knowledge_v2_scores"
    assert callable(score_retention_knowledge_v2)


def test_retention_knowledge_v2_feature_columns_match_contract():
    cols = feature_columns_for_retention_knowledge_v2()
    # key first, then the ordered model-input contract (positional, do not sort)
    assert cols[0] == KEY_COLUMN
    assert tuple(cols[1:]) == FEATURE_COLUMNS
    assert callable(load_retention_knowledge_v2_features)
