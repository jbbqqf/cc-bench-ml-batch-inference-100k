"""Core batch scoring: features -> model input matrix -> scores -> rows.

This module is runtime-agnostic about *how* the rows arrive. The pure-pandas
path (``score_frame``) is what the unit tests and the small-tenant runs use; the
PySpark pandas-UDF path (``score_spark``) wraps the same logic for the nightly
distributed run. Both funnel through ``_build_matrix`` so the model always sees
features the same way.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Iterator

from driftwood.config import settings
from driftwood.logging_utils import get_logger
from driftwood.schemas import FEATURE_COLUMNS, KEY_COLUMN, ScoreRow

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    import numpy as np
    import pandas as pd

    from driftwood.models.loader import LoadedModel

log = get_logger(__name__)


def _build_matrix(frame: "pd.DataFrame") -> "np.ndarray":
    """Project a feature DataFrame into the dense model-input matrix.

    The columns are passed in the exact training order defined by
    ``schemas.FEATURE_COLUMNS`` -- the SavedModel indexes inputs by position, so
    a misordered matrix silently produces garbage scores.
    """
    # Restrict to the model's feature columns (drop the key + any extra columns
    # the query carried along), then stack them into a float32 matrix.
    feature_frame = frame.drop(columns=[KEY_COLUMN], errors="ignore")
    cols = [c for c in feature_frame.columns if c in set(FEATURE_COLUMNS)]
    ordered = sorted(cols)
    matrix = feature_frame[ordered].to_numpy(dtype="float32")
    return matrix


def score_frame(
    frame: "pd.DataFrame",
    model: "LoadedModel",
    asof: str,
) -> list[ScoreRow]:
    """Score a single in-memory batch and return ScoreRow objects.

    ``frame`` must contain ``customer_id`` plus every column in
    ``FEATURE_COLUMNS``. Rows are scored in DataFrame order.
    """
    import numpy as np

    if frame.empty:
        return []

    matrix = _build_matrix(frame)
    scores = np.asarray(model.predict(matrix)).reshape(-1)

    if model.is_binary:
        labels = model.labelize(scores)
    else:
        labels = [None] * len(scores)

    scored_at = datetime.now(timezone.utc).isoformat()
    keys = frame[KEY_COLUMN].astype(str).tolist()

    rows: list[ScoreRow] = []
    for cid, raw, lbl in zip(keys, scores, labels):
        rows.append(
            ScoreRow(
                customer_id=cid,
                model=model.name,
                model_version=model.version,
                score=float(raw),
                label=(int(lbl) if lbl is not None else None),
                scored_for=asof,
                scored_at=scored_at,
            )
        )
    return rows


def iter_score_batches(
    frame: "pd.DataFrame",
    model: "LoadedModel",
    asof: str,
    batch_size: int | None = None,
) -> Iterator[list[ScoreRow]]:
    """Yield ScoreRow batches so a huge frame never lands in memory at once."""
    bs = batch_size or settings.score_batch_size
    for start in range(0, len(frame), bs):
        chunk = frame.iloc[start : start + bs]
        yield score_frame(chunk, model, asof)


def score_spark(spark_df, model: "LoadedModel", asof: str):
    """Distributed scoring via a pandas UDF.

    Broadcasts the model name/version (the SavedModel itself is reloaded per
    executor from GCS -- it's cached by loader.load_model) and maps each Arrow
    batch through ``score_frame``. Returns a Spark DataFrame of score rows.
    """
    from pyspark.sql.types import (
        FloatType,
        IntegerType,
        StringType,
        StructField,
        StructType,
        TimestampType,
    )

    out_schema = StructType(
        [
            StructField("customer_id", StringType(), False),
            StructField("model", StringType(), False),
            StructField("model_version", StringType(), False),
            StructField("score", FloatType(), False),
            StructField("label", IntegerType(), True),
            StructField("scored_for", StringType(), False),
            StructField("scored_at", TimestampType(), False),
        ]
    )

    model_name = model.name
    model_version = model.version

    def _map(pdf_iter):
        import pandas as pd

        from driftwood.models.loader import load_model

        m = load_model(model_name, model_version)
        for pdf in pdf_iter:
            rows = [r.as_bq_row() for r in score_frame(pdf, m, asof)]
            yield pd.DataFrame(rows)

    return spark_df.mapInPandas(_map, schema=out_schema)
