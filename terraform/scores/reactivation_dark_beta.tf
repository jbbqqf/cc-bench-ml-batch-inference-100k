# Per-model score table for Reactivation Dark (beta) (reactivation_dark_beta).
# marcus: the version pointer in the model bucket decides the concrete weights
#
# Lives in the driftwood_scores dataset we own (see ../bq.tf for the dataset
# itself). Schema mirrors driftwood.schemas.SCORE_TABLE_SCHEMA -- keep in lockstep
# with the python side and sql/score_reactivation_dark_beta.sql.
resource "google_bigquery_table" "reactivation_dark_beta_scores" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.scores.dataset_id
  table_id            = "reactivation_dark_beta_scores"
  deletion_protection = false

  time_partitioning {
    type          = "DAY"
    field         = "scored_for"
    expiration_ms = 31536000000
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
    model   = "reactivation_dark_beta"
    variant = "binary"
  })
}
