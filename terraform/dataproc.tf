# Dataproc: the ephemeral Spark cluster the PySpark scoring path runs on when a
# model is too big to fit the single-container pandas path. Most nights the
# Cloud Run job handles it in-process; the heavy churn_v4 sweep falls back to
# submitting a Spark job here.
#
# We keep this as a *standing* cluster in staging (cheap, 2 workers) but prod
# spins it up per-run via the workflow -- TODO(omar): move staging to ephemeral
# too once the workflow templating lands.
resource "google_dataproc_cluster" "spark" {
  project = var.project_id
  name    = "driftwood-spark-${var.env}"
  region  = var.region

  labels = var.labels

  cluster_config {
    staging_bucket = google_storage_bucket.dataproc_staging.name

    master_config {
      num_instances = 1
      machine_type  = "n2-standard-4"
      disk_config {
        boot_disk_size_gb = 100
      }
    }

    worker_config {
      num_instances = var.dataproc_worker_count
      machine_type  = "n2-standard-8"
      disk_config {
        boot_disk_size_gb = 200
      }
    }

    software_config {
      image_version = "2.2-debian12"
      # pandas UDF path needs arrow; pyarrow ships in the image but pin the
      # spark<->arrow handshake on so the vectorised UDF actually vectorises.
      override_properties = {
        "spark:spark.sql.execution.arrow.pyspark.enabled" = "true"
        "dataproc:dataproc.allow.zero.workers"            = "false"
      }
    }

    gce_cluster_config {
      service_account = google_service_account.scorer.email
      service_account_scopes = [
        "https://www.googleapis.com/auth/cloud-platform",
      ]
      # internal IPs only; egress via Cloud NAT (managed in the network project).
      internal_ip_only = true
    }

    # auto-kill idle clusters so a hung run doesn't bleed money over a weekend.
    lifecycle_config {
      idle_delete_ttl = "1800s" # 30m idle -> delete
    }
  }

  depends_on = [
    google_project_service.required,
    google_storage_bucket.dataproc_staging,
  ]
}
