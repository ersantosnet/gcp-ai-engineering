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
  description = "Org-Policy-compliant GCS bucket name for ADK Intermediate artifacts."
  value       = module.base.artifacts_bucket_name
}

output "artifacts_bucket_uri" {
  description = "GCS gs:// URI for ADK Intermediate artifacts."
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

output "pubsub_topic_name" {
  description = "Pub/Sub topic ID for pipeline alert triage events."
  value       = google_pubsub_topic.pipeline_alerts.id
}

output "pubsub_subscription_name" {
  description = "Pub/Sub subscription ID attached to the pipeline alerts topic."
  value       = google_pubsub_subscription.pipeline_alerts_sub.id
}

output "eventarc_message_bus_name" {
  description = "Eventarc message bus resource ID for triage decisions."
  value       = google_eventarc_message_bus.triage_decisions.id
}

output "dlp_deidentify_template_name" {
  description = "Sensitive Data Protection (Cloud DLP) de-identify template name."
  value       = google_data_loss_prevention_deidentify_template.thelook_pii.name
}

output "knowledge_catalog_aspect_type_name" {
  description = "Knowledge Catalog data sensitivity aspect type name (empty when disabled)."
  value       = var.enable_knowledge_catalog_aspect ? google_dataplex_aspect_type.data_sensitivity[0].name : ""
}
