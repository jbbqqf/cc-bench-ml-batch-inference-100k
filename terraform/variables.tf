# Input variables. Defaults are the *staging* values so a bare `terraform apply`
# (or a local plan) can never accidentally touch prod -- you have to pass a prod
# tfvars file explicitly. Mirrors the same staging-is-safe default we bake into
# driftwood.config.   -- omar, 2025-02
variable "env" {
  description = "Deployment environment (staging|prod). Drives a couple of conditionals below."
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["staging", "prod"], var.env)
    error_message = "env must be one of: staging, prod."
  }
}

variable "project_id" {
  description = "GCP project id. staging -> orbit-data-staging, prod -> orbit-data-prod."
  type        = string
  default     = "orbit-data-staging"
}

variable "region" {
  description = "GCP region for all regional resources (Cloud Run job, Dataproc, buckets)."
  type        = string
  default     = "europe-west1"
}

# --- BigQuery datasets --------------------------------------------------------
# These line up 1:1 with driftwood.config defaults. The marts + feature store
# are owned by *other* teams (orbit-data-platform) -- we only reference them for
# IAM, we do NOT create or manage them here.
variable "score_dataset" {
  description = "BigQuery dataset Driftwood writes scores into."
  type        = string
  default     = "driftwood_scores"
}

variable "marts_dataset" {
  description = "Orbit marts dataset (read-only for Driftwood; owned by data-platform)."
  type        = string
  default     = "orbit_marts"
}

variable "feature_dataset" {
  description = "Orbit offline feature store dataset (read-only for Driftwood)."
  type        = string
  default     = "orbit_feature_store"
}

# --- Storage ------------------------------------------------------------------
variable "model_bucket_name" {
  description = "GCS bucket holding TF SavedModels (no gs:// prefix). Defaults to driftwood-models-<env>."
  type        = string
  default     = "driftwood-models-staging"
}

# --- Scorer image -------------------------------------------------------------
variable "scorer_image" {
  description = "Container image for the Cloud Run scorer job (Artifact Registry digest or tag)."
  type        = string
  default     = "europe-west1-docker.pkg.dev/orbit-data-staging/driftwood/scorer:latest"
}

variable "score_batch_size" {
  description = "Batch size passed to the scorer (matches Settings.score_batch_size)."
  type        = number
  default     = 4096
}

# Tuning knob for the nightly Dataproc cluster used by the PySpark path. Kept
# small in staging; prod overrides via tfvars.
variable "dataproc_worker_count" {
  description = "Number of Dataproc workers for the batch Spark cluster."
  type        = number
  default     = 2
}

# Standard labels stamped on everything so finance can split the bill by team.
variable "labels" {
  description = "Common resource labels."
  type        = map(string)
  default = {
    team    = "ml-platform"
    product = "driftwood"
    managed = "terraform"
  }
}
