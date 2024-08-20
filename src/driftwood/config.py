"""Central configuration for Driftwood (nightly batch ML scoring).

This is the *one* place env vars are supposed to be read. PLEASE route new
settings through ``Settings`` instead of scattering ``os.environ[...]`` calls.
There is still at least one stray ``GCP_PROJECT`` read in the pipeline glue that
defaults to *prod* -- it cost us a night of "why is staging writing prod
scores". Centralising config here is the Q3 cleanup.   -- omar, 2025-03

Env vars honoured:
    DRIFTWOOD_ENV            staging | prod        (default: staging)
    DRIFTWOOD_GCP_PROJECT    GCP project id        (default: derived from env)
    DRIFTWOOD_REGION         GCP region            (default: europe-west1)
    DRIFTWOOD_MODEL_BUCKET   override model bucket  (default: gs://driftwood-models-<env>)
    DRIFTWOOD_MARTS_DATASET  override marts dataset (default: orbit_marts)
    DRIFTWOOD_FEATURE_DATASET override feature store (default: orbit_feature_store)
    DRIFTWOOD_SCORE_DATASET  override score dataset (default: driftwood_scores)
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_REGION = "europe-west1"
DEFAULT_MARTS_DATASET = "orbit_marts"
DEFAULT_FEATURE_DATASET = "orbit_feature_store"
DEFAULT_SCORE_DATASET = "driftwood_scores"

# project per environment. staging is the safe default so a forgotten env var
# never writes scores into / reads features from prod.
_PROJECT_BY_ENV = {
    "staging": "orbit-data-staging",
    "prod": "orbit-data-prod",
}

# Models we score every night. The version is baked into the name (we cut a new
# name rather than mutate a pointer -- batch is cheap, reproducibility wins).
SCORED_MODELS = ("churn_v4", "propensity_v2", "ltv_v3")

# Models that emit a probability we threshold into a 0/1 label. LTV is a
# regression head so it is deliberately *not* here.
BINARY_MODELS = frozenset({"churn_v4", "propensity_v2"})


def _env(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    return v.strip()


@dataclass(frozen=True)
class Settings:
    env: str
    project_id: str
    region: str
    # storage
    model_bucket: str
    # bigquery
    marts_dataset: str
    feature_dataset: str
    score_dataset: str
    # which models the nightly run scores
    scored_models: tuple[str, ...] = field(default=SCORED_MODELS)
    # default batch size handed to the pandas/pyspark scoring UDF. Tuned so a
    # single TF predict() call sits comfortably under the executor heap.
    score_batch_size: int = 4096

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @property
    def marts_fqn(self) -> str:
        """``project.dataset`` ref for the Orbit marts."""
        return f"{self.project_id}.{self.marts_dataset}"

    @property
    def feature_fqn(self) -> str:
        """``project.dataset`` ref for the offline feature store."""
        return f"{self.project_id}.{self.feature_dataset}"

    @property
    def score_fqn(self) -> str:
        """``project.dataset`` ref for the Driftwood score outputs."""
        return f"{self.project_id}.{self.score_dataset}"

    def feature_table_fqn(self, table: str) -> str:
        """Fully-qualified ``project.dataset.table`` in the feature store."""
        return f"{self.feature_fqn}.{table}"

    def score_table_fqn(self, table: str) -> str:
        """Fully-qualified ``project.dataset.table`` in the score dataset."""
        return f"{self.score_fqn}.{table}"

    def model_uri(self, model_name: str, version: str | None = None) -> str:
        """gs:// URI for a SavedModel in the registry bucket.

        Layout is ``<model_name>/<version>/`` with a TF SavedModel underneath.
        ``version=None`` points at the model prefix; loader picks the latest.
        """
        base = f"{self.model_bucket.rstrip('/')}/{model_name}"
        return f"{base}/{version}" if version else base


def load_settings() -> Settings:
    env = (_env("DRIFTWOOD_ENV", "staging") or "staging").lower()
    if env not in _PROJECT_BY_ENV:
        raise ValueError(
            f"unknown DRIFTWOOD_ENV={env!r}, expected one of {list(_PROJECT_BY_ENV)}"
        )
    project = _env("DRIFTWOOD_GCP_PROJECT", _PROJECT_BY_ENV[env])
    bucket = _env("DRIFTWOOD_MODEL_BUCKET", f"gs://driftwood-models-{env}")
    return Settings(
        env=env,
        project_id=project or _PROJECT_BY_ENV[env],
        region=_env("DRIFTWOOD_REGION", DEFAULT_REGION) or DEFAULT_REGION,
        model_bucket=bucket or f"gs://driftwood-models-{env}",
        marts_dataset=_env("DRIFTWOOD_MARTS_DATASET", DEFAULT_MARTS_DATASET)
        or DEFAULT_MARTS_DATASET,
        feature_dataset=_env("DRIFTWOOD_FEATURE_DATASET", DEFAULT_FEATURE_DATASET)
        or DEFAULT_FEATURE_DATASET,
        score_dataset=_env("DRIFTWOOD_SCORE_DATASET", DEFAULT_SCORE_DATASET)
        or DEFAULT_SCORE_DATASET,
    )


# module-level singletons -- import these everywhere instead of re-reading env
settings = load_settings()
PROJECT_ID = settings.project_id
REGION = settings.region
MODEL_BUCKET = settings.model_bucket
MARTS_DATASET = settings.marts_dataset
FEATURE_DATASET = settings.feature_dataset
SCORE_DATASET = settings.score_dataset
