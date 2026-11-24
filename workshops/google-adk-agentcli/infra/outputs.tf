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
  description = "Org-Policy-compliant GCS bucket name for ADK AgentCLI artifacts."
  value       = module.base.artifacts_bucket_name
}

output "artifacts_bucket_uri" {
  description = "GCS gs:// URI for ADK AgentCLI artifacts."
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

output "wif_provider_name" {
  description = "Optional Workload Identity Pool Provider resource name (empty when enable_wif_cicd = false)."
  value       = var.enable_wif_cicd ? google_iam_workload_identity_pool_provider.github[0].name : ""
}

output "gke_cluster_name" {
  description = "Optional GKE Autopilot cluster name (empty when enable_gke_autopilot = false)."
  value       = var.enable_gke_autopilot ? google_container_cluster.autopilot[0].name : ""
}
