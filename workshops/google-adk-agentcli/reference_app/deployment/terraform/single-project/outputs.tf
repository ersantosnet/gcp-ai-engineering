# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

output "app_sa_email" {
  description = "Dedicated keyless runtime service account email."
  value       = google_service_account.app_sa.email
}

output "logs_bucket_name" {
  description = "GCS bucket for staging artifacts and evaluation bundles."
  value       = google_storage_bucket.logs_and_artifacts.name
}

output "artifact_registry_repo" {
  description = "Artifact Registry repository ID."
  value       = google_artifact_registry_repository.agent_images.repository_id
}

output "region" {
  description = "Configured GCP deployment region."
  value       = var.region
}
