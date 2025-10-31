# The scorer itself: a Cloud Run *job* (not a service -- it runs to completion
# and exits, one execution per nightly run). The Workflow fans out one execution
# per model, overriding the --model arg via container args at run time.
#
# We pin generation to gen2 so we get the bigger memory ceiling the TF SavedModel
# + pandas UDF path needs.   -- omar, 2025-03
resource "google_cloud_run_v2_job" "scorer" {
  project  = var.project_id
  name     = "driftwood-scorer-${var.env}"
  location = var.region

  labels = var.labels

  template {
    # one task, run to completion. parallelism stays 1 -- the parallelism we care
    # about is *inside* the job (Spark/pandas), not across tasks.
    task_count  = 1
    parallelism = 1

    template {
      service_account = google_service_account.scorer.email

      # the nightly run is long; give it room. 12h is the Cloud Run job ceiling
      # and the full sweep over all models has run ~3h at p99.
      timeout     = "21600s" # 6h
      max_retries = 1

      containers {
        image = var.scorer_image

        # console-script entrypoint is `driftwood`; the workflow appends
        # --model <name> (and optionally --asof) as extra args per execution.
        command = ["driftwood"]
        args    = ["--asof", "AUTO"]

        env {
          name  = "DRIFTWOOD_ENV"
          value = var.env
        }
        env {
          name  = "DRIFTWOOD_GCP_PROJECT"
          value = var.project_id
        }
        env {
          name  = "DRIFTWOOD_REGION"
          value = var.region
        }
        env {
          name  = "DRIFTWOOD_MODEL_BUCKET"
          value = "gs://${var.model_bucket_name}"
        }
        env {
          name  = "DRIFTWOOD_SCORE_DATASET"
          value = var.score_dataset
        }
        # log level: INFO in staging, the job bumps to DEBUG itself on retry.
        env {
          name  = "DRIFTWOOD_LOG_LEVEL"
          value = "INFO"
        }

        resources {
          limits = {
            cpu    = "4"
            memory = "16Gi"
          }
        }
      }
    }
  }

  # API + SA must exist first.
  depends_on = [
    google_project_service.required,
    google_service_account.scorer,
  ]
}

# Cloud Function (gen2) that the scheduler hits to start the workflow. Thin --
# all it does is kick google_workflows_workflow.scoring. Source is deployed by
# CI out of band; we only manage the function shell + its trigger SA wiring.
resource "google_cloudfunctions2_function" "trigger" {
  project  = var.project_id
  name     = "driftwood-trigger-${var.env}"
  location = var.region

  build_config {
    runtime     = "python312"
    entry_point = "start_scoring"
    source {
      storage_source {
        bucket = google_storage_bucket.dataproc_staging.name
        object = "functions/trigger.zip"
      }
    }
  }

  service_config {
    service_account_email = google_service_account.trigger.email
    max_instance_count    = 1
    available_memory      = "256Mi"
    timeout_seconds       = 120

    environment_variables = {
      DRIFTWOOD_ENV   = var.env
      WORKFLOW_NAME   = google_workflows_workflow.scoring.name
      WORKFLOW_REGION = var.region
    }
  }

  labels = var.labels

  depends_on = [google_project_service.required]
}
