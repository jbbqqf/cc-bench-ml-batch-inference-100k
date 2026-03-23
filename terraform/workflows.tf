# Cloud Workflows orchestration: fan out one Cloud Run job execution per model,
# wait for each to finish, then (eventually) flip a freshness marker. The model
# list is inlined here rather than read from config.SCORED_MODELS because the
# workflow is YAML and can't import the package -- keep this list in sync with
# driftwood.config.SCORED_MODELS by hand (there's a test that diffs them in CI).
#   -- priya, 2025-04   TODO: generate this YAML from config so they can't drift.
resource "google_workflows_workflow" "scoring" {
  project         = var.project_id
  name            = "driftwood-scoring-${var.env}"
  region          = var.region
  service_account = google_service_account.scorer.email

  labels = var.labels

  source_contents = <<-EOT
    main:
      params: [event]
      steps:
        - init:
            assign:
              - project: "${var.project_id}"
              - region: "${var.region}"
              - job: "driftwood-scorer-${var.env}"
              - models: ["churn_v4", "propensity_v2", "ltv_v3"]
        - score_each_model:
            for:
              value: model
              in: $${models}
              steps:
                - run_job:
                    call: googleapis.run.v1.namespaces.jobs.run
                    args:
                      name: $${"namespaces/" + project + "/jobs/" + job}
                      location: $${region}
                      body:
                        overrides:
                          containerOverrides:
                            - args: ["--model", $${model}]
                    result: execution
        - done:
            return: "ok"
  EOT

  depends_on = [
    google_project_service.required,
    google_cloud_run_v2_job.scorer,
  ]
}

# Nightly schedule -> hits the trigger function -> starts the workflow. 02:15
# Brussels time, after the orbit feature-store partition for yesterday lands.
resource "google_cloud_scheduler_job" "nightly" {
  project   = var.project_id
  name      = "driftwood-nightly-${var.env}"
  region    = var.region
  schedule  = "15 2 * * *"
  time_zone = "Europe/Brussels"

  http_target {
    http_method = "POST"
    uri         = google_cloudfunctions2_function.trigger.service_config[0].uri

    oidc_token {
      service_account_email = google_service_account.trigger.email
    }
  }

  depends_on = [google_cloudfunctions2_function.trigger]
}
