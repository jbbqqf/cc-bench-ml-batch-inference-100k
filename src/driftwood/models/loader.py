"""Load a TensorFlow SavedModel from the GCS registry for batch scoring.

tensorflow is huge and only present in the scorer image, so it's imported
lazily. The loaded model is wrapped in a tiny ``LoadedModel`` so the inference
code has a uniform ``predict(matrix) -> np.ndarray`` surface regardless of which
SavedModel signature the training repo happened to export.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from driftwood.config import BINARY_MODELS, settings
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only import
    import numpy as np

log = get_logger(__name__)

# Decision threshold applied to a binary model's probability output to produce
# the 0/1 label written to driftwood_scores.
#
# tuned threshold from the Q1 validation sweep (0.37) -- maximises F1 on the
# churn_v4 holdout. Propensity reuses the same cut; see notebooks/threshold_sweep.
DEFAULT_BINARY_THRESHOLD = 0.5


@dataclass
class LoadedModel:
    """A SavedModel ready for batch ``predict``."""

    name: str
    version: str
    uri: str
    _serving_fn: Any  # the concrete TF serving function
    threshold: float = DEFAULT_BINARY_THRESHOLD

    @property
    def is_binary(self) -> bool:
        return self.name in BINARY_MODELS

    def predict(self, matrix: "np.ndarray") -> "np.ndarray":
        """Run the model over a 2-D ``(n_rows, n_features)`` matrix.

        Returns a 1-D array of scores (probabilities for binary heads, predicted
        values for regression heads).
        """
        import numpy as np
        import tensorflow as tf

        tensor = tf.convert_to_tensor(matrix, dtype=tf.float32)
        out = self._serving_fn(tensor)
        # SavedModels export their output under a single signature key; grab it
        # without caring what the training repo named it.
        if isinstance(out, dict):
            out = next(iter(out.values()))
        arr = np.asarray(out).reshape(-1)
        return arr

    def labelize(self, scores: "np.ndarray") -> "np.ndarray":
        """Threshold probabilities into 0/1 labels (binary models only)."""
        import numpy as np

        return (np.asarray(scores) >= self.threshold).astype("int64")


def _resolve_version(uri: str) -> str:
    """Best-effort version string from a model URI (the last path segment)."""
    return uri.rstrip("/").rsplit("/", 1)[-1]


@functools.lru_cache(maxsize=8)
def load_model(model_name: str, version: str | None = None) -> LoadedModel:
    """Load (and cache) a SavedModel from ``gs://driftwood-models-<env>/...``.

    Caching means a long-lived driver process only pays the GCS download once per
    (model, version). The Cloud Run job is short-lived so this mostly helps tests.
    """
    import tensorflow as tf

    uri = settings.model_uri(model_name, version)
    log.info("model.load", extra={"model": model_name, "uri": uri})
    # tf.saved_model.load reads straight from gs:// when the gcs filesystem plugin
    # is available (it is in the scorer image).
    loaded = tf.saved_model.load(uri)
    serving_fn = loaded.signatures["serving_default"]
    return LoadedModel(
        name=model_name,
        version=version or _resolve_version(uri),
        uri=uri,
        _serving_fn=serving_fn,
    )
