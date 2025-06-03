"""Schemas and the model input contract for Driftwood.

``FEATURE_COLUMNS`` is the single source of truth for the order the model expects
its inputs in. The TF SavedModels were trained on a dense matrix built from these
columns *in this exact order* -- the column names are not stored inside the
graph, only their positions. So everything that assembles a model-input matrix
MUST project to this tuple, in this order. Reordering this tuple is a model-
breaking change; bump the model version if you ever have to.

    -- maya, 2024-11 (lifted out of the training repo so batch + serving agree)
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Model input contract.
#
# Order matters. This mirrors the column order the feature pipeline emitted at
# training time (see orbit-features/build_matrix.py @ the v4 churn cut). Do NOT
# alphabetise -- the model indexes by position, not by name.
# ---------------------------------------------------------------------------
FEATURE_COLUMNS: tuple[str, ...] = (
    "tenure_days",
    "recency_days",
    "orders_28d",
    "orders_90d",
    "gmv_90d",
    "avg_order_value_90d",
    "sessions_7d",
    "sessions_28d",
    "support_tickets_90d",
    "discount_rate_90d",
    "is_subscriber",
    "days_since_last_login",
    "category_diversity_90d",
    "refund_rate_180d",
    "email_open_rate_30d",
    "push_optin",
)

# Customer key carried through scoring but NOT fed to the model.
KEY_COLUMN = "customer_id"

# Partition column on the feature-store tables. The nightly run pins to one
# `feature_date` partition (the as-of date), never a range.
FEATURE_DATE_COLUMN = "feature_date"


@dataclass(frozen=True)
class ScoreRow:
    """One output row written to ``driftwood_scores``.

    ``label`` is the thresholded 0/1 decision for binary models (``None`` for the
    regression heads like LTV). ``score`` is always the raw model output
    (probability for binary, predicted value for regression).
    """

    customer_id: str
    model: str
    model_version: str
    score: float
    label: int | None
    scored_for: str  # the as-of date the features were drawn from (ISO date)
    scored_at: str  # job wall-clock timestamp (ISO8601)

    def as_bq_row(self) -> dict:
        """Flatten to a dict matching the ``driftwood_scores.*`` table schema."""
        return {
            "customer_id": self.customer_id,
            "model": self.model,
            "model_version": self.model_version,
            "score": float(self.score),
            "label": self.label,
            "scored_for": self.scored_for,
            "scored_at": self.scored_at,
        }


# BigQuery schema for the score table. Kept here next to ScoreRow so the writer
# in io/bq.py and the row builder never drift apart.
SCORE_TABLE_SCHEMA: tuple[tuple[str, str], ...] = (
    ("customer_id", "STRING"),
    ("model", "STRING"),
    ("model_version", "STRING"),
    ("score", "FLOAT64"),
    ("label", "INT64"),
    ("scored_for", "DATE"),
    ("scored_at", "TIMESTAMP"),
)
