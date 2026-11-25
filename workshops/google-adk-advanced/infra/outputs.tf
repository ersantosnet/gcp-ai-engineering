# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

output "project_id" {
  description = "Targeted Google Cloud project ID."
  value       = module.base.project_id
}

output "region" {
  description = "Configured primary Google Cloud region."
  value       = module.base.region
}

output "artifacts_bucket_name" {
  description = "Org-Policy-compliant GCS bucket name for ADK Advanced artifacts."
  value       = module.base.artifacts_bucket_name
}

output "artifacts_bucket_uri" {
  description = "GCS gs:// URI for ADK Advanced artifacts."
  value       = module.base.artifacts_bucket_uri
}

output "bq_workshop_dataset" {
  description = "BigQuery dataset ID for workshop scratch and copied TheLook tables."
  value       = module.base.bq_workshop_dataset
}

output "bq_analytics_dataset" {
  description = "BigQuery dataset ID for BigQueryAgentAnalyticsPlugin agent_events tables."
  value       = module.base.bq_analytics_dataset
}

output "artifact_registry_repo" {
  description = "Artifact Registry Docker repository URL."
  value       = module.base.artifact_registry_repo
}

output "runtime_service_account_email" {
  description = "Keyless least-privilege runtime service account email."
  value       = module.base.runtime_service_account_email
}

output "secret_manager_secret_id" {
  description = "Secret Manager resource ID for the demo placeholder secret."
  value       = google_secret_manager_secret.thelook_demo.id
}

output "ambient_pubsub_topic_name" {
  description = "Pub/Sub topic ID for ambient agent trigger events."
  value       = google_pubsub_topic.ambient_events.id
}

output "spanner_instance_name" {
  description = "Optional Spanner instance name (empty when enable_spanner = false)."
  value       = var.enable_spanner ? google_spanner_instance.thelook_ops[0].name : ""
}

output "spanner_database_name" {
  description = "Optional Spanner database name (empty when enable_spanner = false)."
  value       = var.enable_spanner ? google_spanner_database.thelook_orders[0].name : ""
}

output "eventarc_message_bus_name" {
  description = "Eventarc message bus resource ID for ambient agent CloudEvents."
  value       = google_eventarc_message_bus.ambient_events.id
}

output "dlp_inspect_template_name" {
  description = "Cloud DLP inspect template resource ID."
  value       = google_data_loss_prevention_inspect_template.thelook_pii.id
}

output "dlp_deidentify_template_name" {
  description = "Cloud DLP de-identify template resource ID (used before Regional Model Armor)."
  value       = google_data_loss_prevention_deidentify_template.thelook_pii.id
}

output "rag_policies_gcs_prefix" {
  description = "GCS prefix holding synthetic TheLook policy markdown files for Vertex AI RAG Engine."
  value       = "gs://${module.base.artifacts_bucket_name}/rag_policies/"
}
