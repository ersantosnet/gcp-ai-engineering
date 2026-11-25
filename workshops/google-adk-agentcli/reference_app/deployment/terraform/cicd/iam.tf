# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

locals {
  deployer_roles = [
    "roles/aiplatform.user",
    "roles/artifactregistry.writer",
    "roles/cloudbuild.builds.builder",
    "roles/run.developer",
    "roles/iam.serviceAccountUser",
  ]

  env_role_pairs = flatten([
    for env_key, proj_id in local.deploy_project_ids : [
      for role in local.deployer_roles : {
        key        = "${env_key}:${role}"
        project_id = proj_id
        role       = role
      }
    ]
  ])
}

resource "google_project_iam_member" "cicd_deploy_roles" {
  for_each = { for pair in local.env_role_pairs : pair.key => pair }
  project  = each.value.project_id
  role     = each.value.role
  member   = "serviceAccount:${google_service_account.cicd_runner_sa.email}"
}
