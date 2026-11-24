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
  description = "Org-Policy-compliant GCS bucket name for ADK Basics artifacts."
  value       = module.base.artifacts_bucket_name
}

output "artifacts_bucket_uri" {
  description = "GCS gs:// URI for ADK Basics artifacts."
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

output "firestore_database_name" {
  description = "Named Firestore Native database ID (empty when enable_firestore = false)."
  value       = var.enable_firestore ? google_firestore_database.sessions[0].name : ""
}

output "vertex_ai_search_data_store_name" {
  description = "Optional Vertex AI Search data store resource name (empty when disabled)."
  value       = var.enable_vertex_ai_search ? google_discovery_engine_data_store.thelook_policies[0].name : ""
}

output "cloud_sql_connection_name" {
  description = "Optional Cloud SQL Postgres connection name (empty when disabled)."
  value       = var.enable_cloud_sql ? google_sql_database_instance.sessions[0].connection_name : ""
}
