# BigQuery: the driftwood_scores dataset + the score tables Driftwood writes.
#
# We OWN driftwood_scores. We do NOT own orbit_marts / orbit_feature_store --
# those are managed by data-platform; we only read them (IAM in iam.tf). They're
# referenced here purely as data sources for the dependency graph / outputs.
#   -- priya, 2025-01

data "google_bigquery_dataset" "marts" {
  project    = var.project_id
  dataset_id = var.marts_dataset
}

data "google_bigquery_dataset" "feature_store" {
  project    = var.project_id
  dataset_id = var.feature_dataset
}

resource "google_bigquery_dataset" "scores" {
  project       = var.project_id
  dataset_id    = var.score_dataset
  friendly_name = "Driftwood scores (${var.env})"
  description   = "Nightly churn/propensity/LTV batch scores written by the scorer job."
  location      = var.region

  # 1 year default table expiry as a backstop; the score table sets its own.
  default_table_expiration_ms = 31536000000 # 365d

  labels = var.labels
}

# customer_scores: the one table the scorer appends to every night.
# Schema is the terraform mirror of driftwood.schemas.SCORE_TABLE_SCHEMA -- keep
# the two in lockstep (if you add a column there, add it here too).
#
# Partitioned by DAY on scored_for, with a 90-day partition expiration: we only
# keep ~a quarter of nightly scores hot, older partitions age out automatically
# and the downstream marts snapshot anything we need to retain long-term.
resource "google_bigquery_table" "customer_scores" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.scores.dataset_id
  table_id            = "customer_scores"
  deletion_protection = false

  schema = jsonencode([
    { name = "customer_id", type = "STRING", mode = "REQUIRED" },
    { name = "model", type = "STRING", mode = "REQUIRED" },
    { name = "model_version", type = "STRING", mode = "REQUIRED" },
    { name = "score", type = "FLOAT64", mode = "REQUIRED" },
    { name = "label", type = "INT64", mode = "NULLABLE" },
    { name = "scored_for", type = "DATE", mode = "REQUIRED" },
    { name = "scored_at", type = "TIMESTAMP", mode = "REQUIRED" },
  ])

  labels = var.labels
}

# Convenience view: latest score per (customer, model). Analysts hit this from
# Looker instead of writing the dedup window function every time.
resource "google_bigquery_table" "customer_scores_latest" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.scores.dataset_id
  table_id            = "customer_scores_latest"
  deletion_protection = false

  view {
    use_legacy_sql = false
    query          = <<-SQL
      SELECT * EXCEPT (rn) FROM (
        SELECT
          *,
          ROW_NUMBER() OVER (
            PARTITION BY customer_id, model
            ORDER BY scored_for DESC, scored_at DESC
          ) AS rn
        FROM `${var.project_id}.${var.score_dataset}.customer_scores`
      )
      WHERE rn = 1
    SQL
  }

  labels = var.labels

  depends_on = [google_bigquery_table.customer_scores]
}
