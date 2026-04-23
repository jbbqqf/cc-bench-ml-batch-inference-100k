import pytest

from driftwood.pipelines import score


def test_unknown_model_rejected():
    with pytest.raises(ValueError):
        score.run_scoring("2026-05-31", "not_a_model")


def test_run_scoring_writes_rows(monkeypatch, fake_frame, fake_model):
    pytest.importorskip("numpy")
    written = {}

    monkeypatch.setattr(score.features, "load_feature_matrix", lambda asof: fake_frame)
    monkeypatch.setattr(score, "load_model", lambda name: fake_model)

    def _capture(table, rows, schema, **kw):
        written["table"] = table
        written["rows"] = list(rows)
        return len(rows)

    monkeypatch.setattr(score.bq, "write_rows", _capture)

    n = score.run_scoring("2026-05-31", "churn_v4")
    assert n == len(fake_frame)
    assert len(written["rows"]) == len(fake_frame)
    assert written["table"].endswith(".driftwood_scores.customer_scores")


def test_dry_run_writes_nothing(monkeypatch, fake_frame, fake_model):
    pytest.importorskip("numpy")
    monkeypatch.setattr(score.features, "load_feature_matrix", lambda asof: fake_frame)
    monkeypatch.setattr(score, "load_model", lambda name: fake_model)

    def _boom(*a, **k):  # pragma: no cover - must not be called
        raise AssertionError("dry run must not write")

    monkeypatch.setattr(score.bq, "write_rows", _boom)
    assert score.run_scoring("2026-05-31", "churn_v4", dry_run=True) == 0


def test_empty_partition_returns_zero(monkeypatch, fake_model):
    pd = pytest.importorskip("pandas")
    monkeypatch.setattr(score.features, "load_feature_matrix", lambda asof: pd.DataFrame())
    monkeypatch.setattr(score, "load_model", lambda name: fake_model)
    assert score.run_scoring("2026-05-31", "churn_v4") == 0
