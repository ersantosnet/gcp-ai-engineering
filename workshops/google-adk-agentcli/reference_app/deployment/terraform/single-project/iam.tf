# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_service_account" "app_sa" {
  project      = var.project_id
  account_id   = "${var.project_name}-app-sa"
  display_name = "TheLook Analyst Stage 4 Keyless Runtime SA"
  description  = "Least-privilege keyless service account for TheLook Analyst."

  depends_on = [google_project_service.required]
}

locals {
  app_sa_roles = toset([
    "roles/aiplatform.user",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataEditor",
    "roles/cloudtrace.agent",
    "roles/logging.logWriter",
    "roles/storage.objectUser",
  ])
}

resource "google_project_iam_member" "app_sa_roles" {
  for_each = local.app_sa_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.app_sa.email}"
}
