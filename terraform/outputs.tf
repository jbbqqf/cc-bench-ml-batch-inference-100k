# Outputs consumed by CI (smoke tests reference the job + workflow names) and by
# humans reading `terraform output` after an apply.

output "scorer_service_account" {
  description = "Email of the SA the nightly scorer runs as."
  value       = google_service_account.scorer.email
}

output "scorer_job_name" {
  description = "Cloud Run job name for the scorer."
  value       = google_cloud_run_v2_job.scorer.name
}

output "scoring_workflow_name" {
  description = "Cloud Workflows workflow that fans out per-model scoring runs."
  value       = google_workflows_workflow.scoring.name
}

output "score_dataset" {
  description = "Fully-qualified driftwood_scores dataset (project.dataset)."
  value       = "${var.project_id}.${google_bigquery_dataset.scores.dataset_id}"
}

output "score_table" {
  description = "Fully-qualified customer_scores table (project.dataset.table)."
  value       = "${var.project_id}.${google_bigquery_dataset.scores.dataset_id}.${google_bigquery_table.customer_scores.table_id}"
}

output "model_bucket" {
  description = "gs:// URI of the model registry bucket."
  value       = "gs://${google_storage_bucket.models.name}"
}

output "dataproc_cluster" {
  description = "Name of the Spark cluster used by the PySpark scoring path."
  value       = google_dataproc_cluster.spark.name
}
