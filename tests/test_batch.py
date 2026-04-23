import pytest

from driftwood.inference import batch
from driftwood.schemas import SCORE_TABLE_SCHEMA, ScoreRow


def test_score_frame_emits_one_row_per_input(fake_frame, fake_model):
    pytest.importorskip("numpy")
    rows = batch.score_frame(fake_frame, fake_model, asof="2026-05-31")
    assert len(rows) == len(fake_frame)
    assert all(isinstance(r, ScoreRow) for r in rows)
    # binary model -> integer label, raw score carried through
    assert all(r.label in (0, 1) for r in rows)
    assert all(r.model == "churn_v4" for r in rows)
    assert all(r.scored_for == "2026-05-31" for r in rows)


def test_score_frame_bq_rows_match_schema(fake_frame, fake_model):
    pytest.importorskip("numpy")
    rows = batch.score_frame(fake_frame, fake_model, asof="2026-05-31")
    cols = {name for name, _ in SCORE_TABLE_SCHEMA}
    for r in rows:
        assert set(r.as_bq_row()) == cols


def test_empty_frame_scores_nothing(fake_model):
    pd = pytest.importorskip("pandas")
    rows = batch.score_frame(pd.DataFrame(), fake_model, asof="2026-05-31")
    assert rows == []


def test_iter_batches_covers_all_rows(fake_frame, fake_model):
    pytest.importorskip("numpy")
    seen = 0
    for chunk in batch.iter_score_batches(fake_frame, fake_model, "2026-05-31", batch_size=2):
        seen += len(chunk)
    assert seen == len(fake_frame)
