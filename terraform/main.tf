# Project-level wiring: required APIs + the service accounts the rest of the
# stack hangs off. Everything resource-y is split into the per-concern files
# (bq.tf, gcs.tf, cloudrun.tf, ...). This file is just the glue.
#
# NOTE: we enable APIs here rather than relying on them being on already --
# spinning up a fresh sandbox project should be a single `terraform apply`.
#   -- maya, 2024-12

locals {
  # short suffix used in resource names so staging/prod never collide if someone
  # points both at the same project by mistake.
  name_suffix = var.env

  # the service account email is referenced from iam.tf + cloudrun.tf + workflows.tf
  scorer_sa_email = google_service_account.scorer.email
}

resource "google_project_service" "required" {
  for_each = toset([
    "bigquery.googleapis.com",
    "run.googleapis.com",
    "cloudfunctions.googleapis.com",
    "workflows.googleapis.com",
    "dataproc.googleapis.com",
    "storage.googleapis.com",
    "cloudscheduler.googleapis.com",
    "eventarc.googleapis.com",
  ])

  project = var.project_id
  service = each.value

  # don't rip the APIs out from under a running job on `terraform destroy`
  disable_on_destroy = false
}

# The identity the nightly scorer runs as. Cloud Run job, the Workflow, and the
# Dataproc cluster all assume this SA. IAM grants for it live in iam.tf.
resource "google_service_account" "scorer" {
  project      = var.project_id
  account_id   = "driftwood-scorer-${local.name_suffix}"
  display_name = "Driftwood batch scorer (${var.env})"
  description  = "Runs the nightly Cloud Run scoring job; reads features, writes scores."
}

# Separate, lower-privileged identity for the Cloud Function that *triggers* the
# workflow. It should only be able to kick the workflow, nothing else.
resource "google_service_account" "trigger" {
  project      = var.project_id
  account_id   = "driftwood-trigger-${local.name_suffix}"
  display_name = "Driftwood scoring trigger (${var.env})"
  description  = "Cloud Function identity that starts the scoring workflow on schedule."
}
