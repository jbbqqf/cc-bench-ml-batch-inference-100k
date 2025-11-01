# GCS: the model registry bucket. Layout is <model_name>/<version>/<SavedModel>,
# matching Settings.model_uri(). The loader reads from here at job start.
#   -- maya, 2024-12
resource "google_storage_bucket" "models" {
  project  = var.project_id
  name     = var.model_bucket_name
  location = var.region

  # uniform IAM (no per-object ACLs) -- access is granted to the scorer SA in
  # iam.tf, read-only.
  uniform_bucket_level_access = true

  # models are immutable artefacts; keep versions but don't let the bucket grow
  # without bound. 10 most recent versions of each model is plenty for rollback.
  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      num_newer_versions = 10
    }
    action {
      type = "Delete"
    }
  }

  # don't accidentally nuke the model registry on a destroy in prod.
  force_destroy = false

  labels = var.labels
}

# Staging artefacts for Dataproc (jars, the PySpark entrypoint zip, init script).
# Separate from the model bucket so a model-registry IAM grant can't read code.
resource "google_storage_bucket" "dataproc_staging" {
  project                     = var.project_id
  name                        = "driftwood-dataproc-${var.env}"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = true

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }

  labels = var.labels
}
