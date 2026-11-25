# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_service_account" "cicd_runner_sa" {
  project      = var.cicd_runner_project_id
  account_id   = "${var.project_name}-cicd-sa"
  display_name = "TheLook Analyst Keyless CI/CD Runner SA"
  description  = "Keyless service account impersonated by GitHub Actions via WIF OIDC."

  depends_on = [google_project_service.cicd_apis]
}

resource "google_service_account" "env_app_sa" {
  for_each     = local.deploy_project_ids
  project      = each.value
  account_id   = "${var.project_name}-${each.key}-sa"
  display_name = "TheLook Analyst ${title(each.key)} Runtime SA"
  description  = "Least-privilege keyless runtime identity for ${each.key}."

  depends_on = [google_project_service.cicd_apis]
}
