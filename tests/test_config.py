import driftwood.config as cfg


def test_staging_is_default(monkeypatch):
    monkeypatch.delenv("DRIFTWOOD_ENV", raising=False)
    monkeypatch.delenv("DRIFTWOOD_GCP_PROJECT", raising=False)
    monkeypatch.delenv("DRIFTWOOD_MODEL_BUCKET", raising=False)
    s = cfg.load_settings()
    assert s.env == "staging"
    assert s.project_id == "orbit-data-staging"
    assert s.model_bucket == "gs://driftwood-models-staging"
    assert s.marts_dataset == "orbit_marts"
    assert s.feature_dataset == "orbit_feature_store"
    assert s.score_dataset == "driftwood_scores"


def test_prod_project_mapping(monkeypatch):
    monkeypatch.setenv("DRIFTWOOD_ENV", "prod")
    monkeypatch.delenv("DRIFTWOOD_GCP_PROJECT", raising=False)
    s = cfg.load_settings()
    assert s.is_prod
    assert s.project_id == "orbit-data-prod"
    assert s.model_bucket == "gs://driftwood-models-prod"


def test_unknown_env_raises(monkeypatch):
    monkeypatch.setenv("DRIFTWOOD_ENV", "qa")
    try:
        cfg.load_settings()
    except ValueError:
        return
    raise AssertionError("expected ValueError for unknown env")


def test_dataset_fqns(monkeypatch):
    monkeypatch.setenv("DRIFTWOOD_ENV", "staging")
    s = cfg.load_settings()
    assert s.score_fqn == "orbit-data-staging.driftwood_scores"
    assert s.feature_table_fqn("customer_features_daily").endswith(
        ".orbit_feature_store.customer_features_daily"
    )
    assert s.score_table_fqn("customer_scores").endswith(
        ".driftwood_scores.customer_scores"
    )


def test_model_uri_layout(monkeypatch):
    monkeypatch.setenv("DRIFTWOOD_ENV", "staging")
    s = cfg.load_settings()
    assert s.model_uri("churn_v4") == "gs://driftwood-models-staging/churn_v4"
    assert (
        s.model_uri("churn_v4", "20260101T0000")
        == "gs://driftwood-models-staging/churn_v4/20260101T0000"
    )
