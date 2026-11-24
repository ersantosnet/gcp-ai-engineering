# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

output "project_id" {
  description = "Targeted Google Cloud project ID."
  value       = var.project_id
}

output "region" {
  description = "Configured primary Google Cloud region."
  value       = var.region
}

output "enabled_apis" {
  description = "Set of Google Cloud APIs enabled by the base module."
  value       = [for svc in google_project_service.apis : svc.service]
}

output "artifacts_bucket_name" {
  description = "Org-Policy-compliant GCS bucket name for workshop artifacts and staging."
  value       = google_storage_bucket.artifacts.name
}

output "artifacts_bucket_uri" {
  description = "GCS gs:// URI for the workshop artifacts bucket."
  value       = "gs://${google_storage_bucket.artifacts.name}"
}

output "bq_workshop_dataset" {
  description = "BigQuery dataset ID for workshop scratch and copied TheLook tables."
  value       = var.manage_shared_datasets ? google_bigquery_dataset.adk_workshop[0].dataset_id : var.bq_workshop_dataset_id
}

output "bq_analytics_dataset" {
  description = "BigQuery dataset ID for BigQueryAgentAnalyticsPlugin agent_events tables."
  value       = var.manage_shared_datasets ? google_bigquery_dataset.agent_analytics[0].dataset_id : var.bq_analytics_dataset_id
}

output "artifact_registry_repo" {
  description = "Artifact Registry Docker repository URL (<region>-docker.pkg.dev/<project>/<repo>)."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agents.repository_id}"
}

output "runtime_service_account_email" {
  description = "Keyless least-privilege runtime service account email."
  value       = google_service_account.runtime.email
}

output "runtime_service_account_name" {
  description = "Fully qualified resource name of the runtime service account (for IAM bindings)."
  value       = google_service_account.runtime.name
}

output "common_labels" {
  description = "Standardized labels map applied across workshop resources."
  value       = local.common_labels
}
