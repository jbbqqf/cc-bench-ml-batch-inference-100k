# Apache-2.0 -- Copyright Orbit ML Platform
"""Shared pytest fixtures.

These fakes let the inference/pipeline tests run without tensorflow, pyspark, a
real BigQuery feature store, or a GCS model bucket. The heavy deps are only
installed in the scorer image, never in CI, so the package imports them lazily
and the tests below stub the seams the brief promises are stable:

  * ``driftwood.features.load.load_feature_matrix`` -- returns a fake frame
  * ``driftwood.models.loader.load_model``          -- returns a fake model
  * ``driftwood.io.bq.write_rows``                  -- captures rows in memory

so we never import tf / pyspark / google-cloud at test time.   -- maya
"""
from __future__ import annotations

import pytest

from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN


class FakeModel:
    """A stand-in for loader.LoadedModel with a deterministic predict()."""

    def __init__(self, name: str = "churn_v4", version: str = "vTEST", binary: bool = True):
        self.name = name
        self.version = version
        self._binary = binary
        self.threshold = 0.5

    @property
    def is_binary(self) -> bool:
        return self._binary

    def predict(self, matrix):
        # one score per row: mean of the row, squashed into (0, 1)-ish range.
        return [float(sum(row) / (len(row) or 1)) for row in matrix]

    def labelize(self, scores):
        return [int(s >= self.threshold) for s in scores]


@pytest.fixture
def fake_frame():
    """A 3-row feature frame with key + every FEATURE_COLUMN present."""
    pd = pytest.importorskip("pandas")
    data = {KEY_COLUMN: ["c1", "c2", "c3"]}
    for i, col in enumerate(FEATURE_COLUMNS):
        data[col] = [float(i), float(i + 1), float(i + 2)]
    return pd.DataFrame(data)


@pytest.fixture
def fake_model():
    return FakeModel()
