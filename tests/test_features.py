# Apache-2.0 -- Copyright Orbit ML Platform
"""Tests for the feature-store reader (driftwood.features.load).

These deliberately stub driftwood.io.bq.read_dataframe so nothing touches a real
BigQuery client -- we only care that the loader builds the right SQL, projects
the key + feature contract, and hands back whatever frame the read returns.

NB: we assert on the *shape* of the query (table fqn, projected columns) but not
on column ordering -- the inference layer owns re-projection to the training
contract, so asserting order here would just couple us to an impl detail.  -- priya
"""
import pytest

from driftwood.features import load as features
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN


def test_feature_query_projects_key_and_contract():
    sql = features.feature_query("2026-05-31")
    # key first, then every model feature column comes along for the ride
    assert KEY_COLUMN in sql
    for col in FEATURE_COLUMNS:
        assert col in sql


def test_feature_query_targets_feature_store_table():
    sql = features.feature_query("2026-05-31")
    # fully-qualified <project>.<dataset>.<table>, never an f-string'd literal project
    assert "orbit_feature_store.customer_features_daily" in sql
    assert "`" in sql  # backtick-quoted table ref


def test_feature_query_pins_to_asof_partition():
    # The nightly run reads exactly ONE feature_date partition -- the as-of date --
    # so a re-run for the same asof is reproducible. The WHERE clause encodes that
    # pin; this guards against someone dropping the partition filter and triggering
    # a full-table scan across every feature_date.  -- priya, 2025-08
    sql = features.feature_query("2026-05-31")
    assert "feature_date" in sql
    assert "CURRENT_DATE()" in sql


def test_feature_query_custom_table_name():
    sql = features.feature_query("2026-05-31", table="customer_features_weekly")
    assert "customer_features_weekly" in sql


def test_expected_columns_is_key_plus_contract():
    cols = features.expected_columns()
    assert cols[0] == KEY_COLUMN
    # key + the full feature contract, nothing dropped
    assert len(cols) == 1 + len(FEATURE_COLUMNS)
    assert set(cols[1:]) == set(FEATURE_COLUMNS)


def test_load_feature_matrix_returns_read_result(monkeypatch):
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({KEY_COLUMN: ["c1", "c2"]})
    captured = {}

    def _fake_read(sql):
        captured["sql"] = sql
        return frame

    monkeypatch.setattr(features.bq, "read_dataframe", _fake_read)
    out = features.load_feature_matrix("2026-05-31")
    assert out is frame
    assert "customer_features_daily" in captured["sql"]
