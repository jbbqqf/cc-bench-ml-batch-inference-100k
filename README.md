# Driftwood

Nightly **batch ML scoring** over the Orbit warehouse.

Driftwood reads features from the **Orbit feature store** (BigQuery
`orbit_feature_store`), applies TensorFlow `SavedModel`s in batch (PySpark +
pandas UDFs), and writes **churn / propensity / LTV** scores to the
`driftwood_scores` BigQuery dataset.

It runs as a **Cloud Run job** (`europe-west1`), triggered by a Cloud Function
and orchestrated by Cloud Workflows, which fans out one task per model over
`config.SCORED_MODELS`. Experiments live in the `notebooks/` Jupyter notebooks.

## Layout

```
src/driftwood/
  config.py            central settings (env, project, buckets, datasets, models)
  logging_utils.py     structured json logging for Cloud Run jobs
  schemas.py           FEATURE_COLUMNS (model input contract) + ScoreRow
  io/
    bq.py              BigQuery read/write (lazy google import)
  spark/
    session.py         SparkSession builder (lazy pyspark)
  models/
    loader.py          load a TF SavedModel from the GCS registry
  features/
    load.py            read the feature matrix from the BQ feature store
  inference/
    batch.py           core: features -> matrix -> model -> ScoreRows
  pipelines/
    score.py           entrypoint: run_scoring(asof, model) + main()
```

## Config

Everything env-driven goes through `driftwood.config`. The knobs that matter:

| env var                     | meaning                       | default                       |
| --------------------------- | ----------------------------- | ----------------------------- |
| `DRIFTWOOD_ENV`             | `staging` \| `prod`           | `staging`                     |
| `DRIFTWOOD_GCP_PROJECT`     | GCP project id                | derived from `DRIFTWOOD_ENV`  |
| `DRIFTWOOD_REGION`          | GCP region                    | `europe-west1`                |
| `DRIFTWOOD_MODEL_BUCKET`    | override model bucket         | `gs://driftwood-models-<env>` |
| `DRIFTWOOD_MARTS_DATASET`   | override marts dataset        | `orbit_marts`                 |
| `DRIFTWOOD_FEATURE_DATASET` | override feature store        | `orbit_feature_store`         |
| `DRIFTWOOD_SCORE_DATASET`   | override score dataset        | `driftwood_scores`            |

`staging` -> `orbit-data-staging`, `prod` -> `orbit-data-prod`. Staging is the
default so a forgotten env var never reads / writes prod.

## Running locally

```sh
make install
make score                      # dry-run, yesterday, all models (no TF needed for --dry-run wiring)
```

To actually load models + run the distributed path you need the heavy runtimes:

```sh
make install-scoring
DRIFTWOOD_ENV=staging driftwood --asof 2026-05-31 --model churn_v4
```

## Models

Scored model names live in `config.SCORED_MODELS` — currently `churn_v4`,
`propensity_v2` (both binary, thresholded into a 0/1 `label`) and `ltv_v3` (a
regression head, no label). The thresholding logic is in `models/loader.py`.

## The feature contract

`schemas.FEATURE_COLUMNS` is the **ordered** model-input contract: the
SavedModels index inputs by position, so anything that builds a model-input
matrix must project to that tuple in that exact order. Don't alphabetise it.
