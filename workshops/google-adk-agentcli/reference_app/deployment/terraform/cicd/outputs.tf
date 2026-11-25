# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

output "wif_provider_name" {
  description = "Full Workload Identity Provider resource name for google-github-actions/auth@v2."
  value       = google_iam_workload_identity_pool_provider.github_provider.name
}

output "cicd_runner_sa_email" {
  description = "Keyless CI/CD runner service account email."
  value       = google_service_account.cicd_runner_sa.email
}
