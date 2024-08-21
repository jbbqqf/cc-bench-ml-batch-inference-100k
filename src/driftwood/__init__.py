"""Driftwood -- nightly batch ML scoring over the Orbit warehouse.

Reads features from the Orbit feature store, applies TensorFlow SavedModels in
batch (PySpark + pandas UDFs), and writes churn / propensity / LTV scores to the
``driftwood_scores`` BigQuery dataset.

Public surface other code imports:
    driftwood.config            settings, dataset constants, model names
    driftwood.schemas           FEATURE_COLUMNS, ScoreRow, SCORE_TABLE_SCHEMA
    driftwood.pipelines.score   run_scoring(asof, model), main()
"""
from __future__ import annotations

__version__ = "0.6.2"

from driftwood.config import settings  # noqa: E402,F401  (convenience re-export)
