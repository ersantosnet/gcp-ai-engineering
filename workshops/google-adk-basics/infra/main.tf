# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

module "base" {
  source = "../../google-adk-shared/infra/modules/base"

  project_id              = var.project_id
  region                  = var.region
  bq_location             = var.bq_location
  workshop_slug           = "google-adk-basics"
  workshop_short_name     = "basics"
  manage_shared_datasets  = var.manage_shared_datasets
  active_principal_member = var.active_principal_member
  enable_budget_alert     = var.enable_budget_alert
  billing_account         = var.billing_account
  budget_amount_usd       = var.budget_amount_usd
  force_destroy_storage   = var.force_destroy_storage
  labels                  = var.labels

  extra_apis = toset(compact([
    "firestore.googleapis.com",
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    var.enable_vertex_ai_search ? "discoveryengine.googleapis.com" : "",
    var.enable_cloud_sql ? "sqladmin.googleapis.com" : "",
  ]))

  extra_runtime_sa_roles = toset([
    "roles/datastore.user",
    "roles/discoveryengine.viewer",
    "roles/mcp.toolUser",
  ])
}

resource "google_firestore_database" "sessions" {
  count                   = var.enable_firestore ? 1 : 0
  project                 = var.project_id
  name                    = var.firestore_database_id
  location_id             = var.region
  type                    = "FIRESTORE_NATIVE"
  delete_protection_state = "DELETE_PROTECTION_DISABLED"
  deletion_policy         = "DELETE"

  depends_on = [module.base]
}

resource "google_discovery_engine_data_store" "thelook_policies" {
  count                       = var.enable_vertex_ai_search ? 1 : 0
  project                     = var.project_id
  location                    = var.search_location
  data_store_id               = var.search_data_store_id
  display_name                = "TheLook Policy Documents"
  industry_vertical           = "GENERIC"
  content_config              = "CONTENT_REQUIRED"
  solution_types              = ["SOLUTION_TYPE_SEARCH"]
  create_advanced_site_search = false

  depends_on = [module.base]
}

resource "google_sql_database_instance" "sessions" {
  count               = var.enable_cloud_sql ? 1 : 0
  project             = var.project_id
  name                = var.cloud_sql_instance_name
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = false

  settings {
    tier              = var.cloud_sql_tier
    availability_type = "ZONAL"
    disk_autoresize   = false
    disk_size         = 10
    user_labels       = module.base.common_labels
  }

  depends_on = [module.base]
}

resource "google_sql_database" "adk_sessions" {
  count    = var.enable_cloud_sql ? 1 : 0
  project  = var.project_id
  instance = google_sql_database_instance.sessions[0].name
  name     = "adk_sessions"
}
