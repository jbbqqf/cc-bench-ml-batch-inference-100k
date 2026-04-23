from driftwood.schemas import (
    FEATURE_COLUMNS,
    KEY_COLUMN,
    SCORE_TABLE_SCHEMA,
    ScoreRow,
)


def test_feature_columns_is_ordered_tuple():
    # the model input contract must be an ordered, hashable sequence
    assert isinstance(FEATURE_COLUMNS, tuple)
    assert len(FEATURE_COLUMNS) == len(set(FEATURE_COLUMNS))  # no dupes
    assert KEY_COLUMN not in FEATURE_COLUMNS


def test_score_row_roundtrips_to_bq():
    row = ScoreRow(
        customer_id="c1",
        model="churn_v4",
        model_version="vTEST",
        score=0.42,
        label=1,
        scored_for="2026-05-31",
        scored_at="2026-06-01T02:00:00+00:00",
    )
    d = row.as_bq_row()
    cols = {name for name, _ in SCORE_TABLE_SCHEMA}
    assert set(d) == cols
    assert d["score"] == 0.42
    assert d["label"] == 1


def test_regression_row_allows_null_label():
    row = ScoreRow(
        customer_id="c2",
        model="ltv_v3",
        model_version="vTEST",
        score=128.5,
        label=None,
        scored_for="2026-05-31",
        scored_at="2026-06-01T02:00:00+00:00",
    )
    assert row.as_bq_row()["label"] is None
