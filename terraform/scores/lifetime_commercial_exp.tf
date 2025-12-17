# Per-model score table for Lifetime Commercial (exp) (lifetime_commercial_exp).
# owolabi: the version pointer in the model bucket decides the concrete weights
#
# Lives in the driftwood_scores dataset we own (see ../bq.tf for the dataset
# itself). Schema mirrors driftwood.schemas.SCORE_TABLE_SCHEMA -- keep in lockstep
# with the python side and sql/score_lifetime_commercial_exp.sql.
resource "google_bigquery_table" "lifetime_commercial_exp_scores" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.scores.dataset_id
  table_id            = "lifetime_commercial_exp_scores"
  deletion_protection = false

  time_partitioning {
    type          = "DAY"
    field         = "scored_for"
    expiration_ms = 15552000000
  }

  clustering = ["model", "customer_id"]

  schema = jsonencode([
    { name = "customer_id", type = "STRING", mode = "REQUIRED" },
    { name = "model", type = "STRING", mode = "REQUIRED" },
    { name = "model_version", type = "STRING", mode = "REQUIRED" },
    { name = "score", type = "FLOAT64", mode = "REQUIRED" },
    { name = "label", type = "INT64", mode = "NULLABLE" },
    { name = "scored_for", type = "DATE", mode = "REQUIRED" },
    { name = "scored_at", type = "TIMESTAMP", mode = "REQUIRED" },
  ])

  labels = merge(var.labels, {
    model   = "lifetime_commercial_exp"
    variant = "regression"
  })
}
