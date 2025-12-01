# Per-model score table for Dormancy Institution (lite) (dormancy_institution_lite).
# yuki: the partition we read is the as-of feature_date, not ingest time
#
# Lives in the driftwood_scores dataset we own (see ../bq.tf for the dataset
# itself). Schema mirrors driftwood.schemas.SCORE_TABLE_SCHEMA -- keep in lockstep
# with the python side and sql/score_dormancy_institution_lite.sql.
resource "google_bigquery_table" "dormancy_institution_lite_scores" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.scores.dataset_id
  table_id            = "dormancy_institution_lite_scores"
  deletion_protection = false

  time_partitioning {
    type          = "DAY"
    field         = "scored_for"
    expiration_ms = 7776000000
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
    model   = "dormancy_institution_lite"
    variant = "binary"
  })
}
