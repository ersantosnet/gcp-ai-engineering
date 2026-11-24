# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

locals {
  artifacts_bucket_name     = var.artifacts_bucket_name != "" ? var.artifacts_bucket_name : "${var.project_id}-adk-${var.workshop_short_name}"
  artifact_registry_repo_id = var.artifact_registry_repo_id != "" ? var.artifact_registry_repo_id : var.workshop_slug
  runtime_sa_id             = var.runtime_sa_id != "" ? var.runtime_sa_id : "adk-${var.workshop_short_name}-rt"
  normalized_billing_id     = trimprefix(trimspace(var.billing_account), "billingAccounts/")

  common_labels = merge(
    {
      workshop       = "google-adk"
      workshop_track = var.workshop_slug
      managed_by     = "terraform"
    },
    var.labels,
  )

  base_apis = toset([
    "serviceusage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "aiplatform.googleapis.com",
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "storage.googleapis.com",
    "artifactregistry.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "cloudtrace.googleapis.com",
  ])

  enabled_apis = setunion(
    local.base_apis,
    var.extra_apis,
    var.enable_budget_alert ? toset(["billingbudgets.googleapis.com"]) : toset([]),
  )

  base_runtime_roles = toset([
    "roles/aiplatform.user",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataViewer",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/cloudtrace.agent",
    "roles/artifactregistry.reader",
  ])

  runtime_sa_roles = setunion(local.base_runtime_roles, var.extra_runtime_sa_roles)
}

# ------------------------------------------------------------------------------
# 1. Google Cloud API Activation (disable_on_destroy = false for safety)
# ------------------------------------------------------------------------------

resource "google_project_service" "apis" {
  for_each                   = local.enabled_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

data "google_project" "current" {
  count      = var.enable_budget_alert ? 1 : 0
  project_id = var.project_id

  depends_on = [google_project_service.apis]
}

# ------------------------------------------------------------------------------
# 2. Org-Policy-Compliant Cloud Storage Bucket (UBLA, PAP Enforced, 7-Day TTL)
# ------------------------------------------------------------------------------

resource "google_storage_bucket" "artifacts" {
  project                     = var.project_id
  name                        = local.artifacts_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_storage
  labels                      = local.common_labels

  lifecycle_rule {
    condition {
      age = var.bucket_lifecycle_days
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.apis]
}

# ------------------------------------------------------------------------------
# 3. BigQuery Datasets (adk_workshop & agent_analytics with Default Expiration)
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "adk_workshop" {
  count                       = var.manage_shared_datasets ? 1 : 0
  project                     = var.project_id
  dataset_id                  = var.bq_workshop_dataset_id
  location                    = var.bq_location
  friendly_name               = "Google ADK Workshop Dataset"
  description                 = "Scratch tables and copied TheLook ecommerce tables with automatic table expiration."
  default_table_expiration_ms = var.bq_default_table_expiration_ms
  delete_contents_on_destroy  = var.force_destroy_storage
  labels                      = local.common_labels

  depends_on = [google_project_service.apis]
}

resource "google_bigquery_dataset" "agent_analytics" {
  count                       = var.manage_shared_datasets ? 1 : 0
  project                     = var.project_id
  dataset_id                  = var.bq_analytics_dataset_id
  location                    = var.bq_location
  friendly_name               = "Google ADK Agent Analytics Dataset"
  description                 = "BigQueryAgentAnalyticsPlugin agent_events telemetry tables with automatic expiration."
  default_table_expiration_ms = var.bq_default_table_expiration_ms
  delete_contents_on_destroy  = var.force_destroy_storage
  labels                      = local.common_labels

  depends_on = [google_project_service.apis]
}

# ------------------------------------------------------------------------------
# 4. Artifact Registry Docker Repository
# ------------------------------------------------------------------------------

resource "google_artifact_registry_repository" "agents" {
  project       = var.project_id
  location      = var.region
  repository_id = local.artifact_registry_repo_id
  description   = "Container images for ${var.workshop_slug} ADK agents and MCP servers."
  format        = "DOCKER"
  labels        = local.common_labels

  depends_on = [google_project_service.apis]
}

# ------------------------------------------------------------------------------
# 5. Keyless Runtime Service Account (Zero JSON Keys) & Least-Privilege IAM
# ------------------------------------------------------------------------------

resource "google_service_account" "runtime" {
  project      = var.project_id
  account_id   = local.runtime_sa_id
  display_name = "ADK Runtime SA (${var.workshop_short_name})"
  description  = "Keyless least-privilege runtime service account for ${var.workshop_slug}."

  depends_on = [google_project_service.apis]
}

resource "google_project_iam_member" "runtime_roles" {
  for_each = local.runtime_sa_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_storage_bucket_iam_member" "runtime_artifacts_objects" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_bigquery_dataset_iam_member" "runtime_workshop_editor" {
  count      = var.manage_shared_datasets ? 1 : 0
  project    = var.project_id
  dataset_id = google_bigquery_dataset.adk_workshop[0].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_bigquery_dataset_iam_member" "runtime_analytics_editor" {
  count      = var.manage_shared_datasets ? 1 : 0
  project    = var.project_id
  dataset_id = google_bigquery_dataset.agent_analytics[0].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_project_iam_member" "active_principal_mcp" {
  count   = var.active_principal_member != "" ? 1 : 0
  project = var.project_id
  role    = "roles/mcp.toolUser"
  member  = var.active_principal_member

  depends_on = [google_project_service.apis]
}

# ------------------------------------------------------------------------------
# 6. Optional Cloud Billing Budget Alert (Disabled by Default)
# ------------------------------------------------------------------------------

resource "google_billing_budget" "workshop" {
  count           = var.enable_budget_alert ? 1 : 0
  billing_account = local.normalized_billing_id
  display_name    = "ADK Workshop Budget (${var.workshop_slug})"

  budget_filter {
    projects               = ["projects/${data.google_project.current[0].number}"]
    credit_types_treatment = "INCLUDE_ALL_CREDITS"
  }

  amount {
    specified_amount {
      currency_code = var.budget_currency_code
      units         = tostring(var.budget_amount_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }

  threshold_rules {
    threshold_percent = 0.8
  }

  threshold_rules {
    threshold_percent = 1.0
  }

  lifecycle {
    precondition {
      condition     = !var.enable_budget_alert || (trimspace(var.billing_account) != "" && trimspace(local.normalized_billing_id) != "")
      error_message = "billing_account must be set to a non-empty Cloud Billing account ID when enable_budget_alert is true."
    }
  }

  depends_on = [google_project_service.apis]
}
