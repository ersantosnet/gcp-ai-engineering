# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

locals {
  deploy_project_ids = {
    staging = var.staging_project_id
    prod    = var.prod_project_id
  }

  github_repo_full = "${var.repository_owner}/${var.repository_name}"

  cicd_required_apis = toset([
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "run.googleapis.com",
    "sts.googleapis.com",
  ])
}
