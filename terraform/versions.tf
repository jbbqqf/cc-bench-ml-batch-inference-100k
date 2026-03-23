# Terraform + provider pins for the Driftwood batch-scoring stack.
#
# We deliberately stay on the google (not google-beta) provider where we can --
# the only beta-ish surface we touch is the Cloud Run *job*, which has been GA
# on the v5 provider for a while now. Keep this in sync with the version Cloud
# Build uses (see ci/terraform.yaml).   -- omar, 2025-02
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.30"
    }
  }

  # Remote state lives in the ops bucket, one prefix per env. The bucket itself
  # is managed out-of-band (chicken/egg) -- do NOT add it as a resource here.
  backend "gcs" {
    bucket = "orbit-tfstate"
    prefix = "driftwood"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
