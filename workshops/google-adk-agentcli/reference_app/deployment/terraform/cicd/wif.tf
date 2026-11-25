# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_iam_workload_identity_pool" "github_pool" {
  project                   = var.cicd_runner_project_id
  workload_identity_pool_id = "${var.project_name}-gh-pool"
  display_name              = "TheLook Analyst GitHub Actions Pool"
  description               = "Keyless OIDC federation pool compliant with disableServiceAccountKeyCreation."

  depends_on = [google_project_service.cicd_apis]
}

resource "google_iam_workload_identity_pool_provider" "github_provider" {
  project                            = var.cicd_runner_project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github_pool.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub Actions OIDC Provider"
  attribute_condition                = "assertion.repository == '${local.github_repo_full}'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.actor"      = "assertion.actor"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github_wif_binding" {
  service_account_id = google_service_account.cicd_runner_sa.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github_pool.name}/attribute.repository/${local.github_repo_full}"
}
