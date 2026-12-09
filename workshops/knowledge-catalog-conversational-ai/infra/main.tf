# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

locals {
  workshop_bucket_name = var.workshop_bucket_name != "" ? var.workshop_bucket_name : "${var.project_id}-kc-ai-workshop"

  core_workshop_apis = toset([
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "geminidataanalytics.googleapis.com",
    "cloudaicompanion.googleapis.com",
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "bigqueryunified.googleapis.com",
    "biglake.googleapis.com",
    "dataform.googleapis.com",
    "compute.googleapis.com",
    "storage.googleapis.com",
    "aiplatform.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "pubsub.googleapis.com",
    "discoveryengine.googleapis.com",
    "agentregistry.googleapis.com",
    "serviceusage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])

  optional_apis = setunion(
    var.enable_alloydb ? toset(["alloydb.googleapis.com"]) : toset([]),
    var.enable_cloud_sql ? toset(["sqladmin.googleapis.com"]) : toset([]),
    var.enable_spanner ? toset(["spanner.googleapis.com"]) : toset([]),
    var.enable_looker_bridge ? toset(["looker.googleapis.com"]) : toset([]),
    var.enable_vertex_ai_search ? toset(["dialogflow.googleapis.com"]) : toset([]),
    var.enable_budget_alert ? toset(["billingbudgets.googleapis.com"]) : toset([]),
  )

  workshop_apis              = setunion(local.core_workshop_apis, local.optional_apis)
  provision_notebook_network = var.create_notebook_network || var.enable_network_pga

  kc_ai_connection_roles = toset([
    "roles/storage.objectViewer",
    "roles/aiplatform.user",
    "roles/serviceusage.serviceUsageConsumer",
  ])

  active_principal_roles = var.active_principal_member != "" ? toset([
    "roles/dataplex.admin",
    "roles/datalineage.editor",
    "roles/bigquery.admin",
    "roles/storage.objectAdmin",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.admin",
    "roles/pubsub.editor",
  ]) : toset([])
}

# Both providers set user_project_override = true and billing_project = var.project_id
# so user ADC quota-project billing works cleanly for Dataplex, DLP, and Conversational Analytics.
provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

provider "google-beta" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

# ------------------------------------------------------------------------------
# 1. API Enablement (Never disables shared project services on destroy)
# ------------------------------------------------------------------------------

resource "google_project_service" "workshop_apis" {
  for_each                   = local.workshop_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# ------------------------------------------------------------------------------
# 2. Org-Policy-Compliant GCS Bucket (UBLA + Enforced PAP, 14-Day Lifecycle)
# ------------------------------------------------------------------------------

resource "google_storage_bucket" "workshop_assets" {
  project                     = var.project_id
  name                        = local.workshop_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_bucket
  labels                      = var.labels

  lifecycle_rule {
    condition {
      age            = 14
      matches_prefix = ["tmp/", "exports/", "metadata_jobs/"]
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [
    google_project_service.workshop_apis["storage.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 3. BigQuery Dataset (7-Day Default Table TTL) & Cloud Resource Connection
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "workshop" {
  count                       = var.manage_shared_datasets ? 1 : 0
  project                     = var.project_id
  dataset_id                  = var.bq_dataset_id
  location                    = var.bq_location
  friendly_name               = "Knowledge Catalog & Conversational AI Workshop"
  description                 = "4-vertical synthetic enterprise data mesh with 7-day table expiration."
  default_table_expiration_ms = 604800000
  delete_contents_on_destroy  = true
  labels                      = var.labels

  depends_on = [
    google_project_service.workshop_apis["bigquery.googleapis.com"],
  ]
}

resource "google_bigquery_connection" "kc_ai_conn" {
  project       = var.project_id
  connection_id = var.bq_connection_id
  location      = var.bq_location
  friendly_name = "Knowledge Catalog & BigLake ObjectTable Connection"
  description   = "Google-managed Cloud Resource connection for GCS knowledge_signals Object Tables."

  cloud_resource {}

  depends_on = [
    google_project_service.workshop_apis["bigqueryconnection.googleapis.com"],
    google_project_service.workshop_apis["biglake.googleapis.com"],
  ]
}

resource "time_sleep" "wait_kc_ai_conn_sa" {
  create_duration = "30s"

  triggers = {
    connection_sa = google_bigquery_connection.kc_ai_conn.cloud_resource[0].service_account_id
  }

  depends_on = [
    google_bigquery_connection.kc_ai_conn,
  ]
}

resource "google_project_iam_member" "kc_ai_conn_roles" {
  for_each = local.kc_ai_connection_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_bigquery_connection.kc_ai_conn.cloud_resource[0].service_account_id}"

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    time_sleep.wait_kc_ai_conn_sa,
  ]
}

# ------------------------------------------------------------------------------
# 4. Pub/Sub Topic for Knowledge Catalog metadataFeeds (Signature-Only Payloads)
# ------------------------------------------------------------------------------

resource "google_pubsub_topic" "metadata_feeds" {
  project                    = var.project_id
  name                       = var.pubsub_topic_id
  message_retention_duration = "86400s"
  labels                     = var.labels

  depends_on = [
    google_project_service.workshop_apis["pubsub.googleapis.com"],
  ]
}

resource "google_project_service_identity" "dataplex_sa" {
  provider = google-beta
  project  = var.project_id
  service  = "dataplex.googleapis.com"

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
    google_project_service.workshop_apis["serviceusage.googleapis.com"],
  ]
}

resource "google_pubsub_topic_iam_member" "dataplex_metadata_feeds" {
  for_each = toset([
    "roles/pubsub.publisher",
    "roles/pubsub.viewer",
  ])
  project = var.project_id
  topic   = google_pubsub_topic.metadata_feeds.name
  role    = each.value
  member  = "serviceAccount:${google_project_service_identity.dataplex_sa.email}"

  depends_on = [
    google_pubsub_topic.metadata_feeds,
    google_project_service_identity.dataplex_sa,
  ]
}

# ------------------------------------------------------------------------------
# 5. Regional Safety Split (Cloud DLP v2 in Terraform; Model Armor via Python SDK)
# ------------------------------------------------------------------------------

resource "google_data_loss_prevention_deidentify_template" "kc_ai_dlp" {
  count        = var.create_safety_templates ? 1 : 0
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_deidentify_template_id
  display_name = "Knowledge Catalog Workshop PII De-Identification Template"
  description  = "Replaces detected PII infoTypes with [INFO_TYPE] tokens strictly before Regional Model Armor screening."

  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }

  depends_on = [
    google_project_service.workshop_apis["dlp.googleapis.com"],
  ]
}

# Safety Provisioning Split:
# - Regional Model Armor template (`kc-ai-workshop-ma-guard`) is created idempotently via
#   `modelarmor_v1.ModelArmorClient` (`modelarmor.<region>.rep.googleapis.com`) inside
#   `infra/bootstrap_knowledge_catalog.py`, tracked in `kc_ai_lab.ledger`, and deleted by
#   `infra/teardown_knowledge_catalog.py`. Never declare Model Armor templates in Terraform,
#   and never modify project-wide floor settings.

# ------------------------------------------------------------------------------
# 6. Private Google Access Notebook VPC, Opt-In Cloud NAT & Budget Alert
# ------------------------------------------------------------------------------

resource "google_compute_network" "pga_vpc" {
  count                   = local.provision_notebook_network ? 1 : 0
  project                 = var.project_id
  name                    = var.vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Private Google Access VPC ($0/mo idle) compatible with restricted Org Policies for BigQuery Studio and Colab Enterprise runtimes."

  depends_on = [
    google_project_service.workshop_apis["compute.googleapis.com"],
  ]
}

resource "google_compute_subnetwork" "pga_subnet" {
  count                    = local.provision_notebook_network ? 1 : 0
  project                  = var.project_id
  name                     = var.subnet_name
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.pga_vpc[0].id
  private_ip_google_access = true

  dynamic "log_config" {
    for_each = var.enable_vpc_flow_logs ? [1] : []
    content {
      aggregation_interval = "INTERVAL_5_SEC"
      flow_sampling        = 0.5
      metadata             = "INCLUDE_ALL_METADATA"
    }
  }
}

resource "google_compute_subnetwork_iam_member" "active_principal_network_user" {
  count      = var.active_principal_member != "" && local.provision_notebook_network ? 1 : 0
  project    = var.project_id
  region     = var.region
  subnetwork = google_compute_subnetwork.pga_subnet[0].name
  role       = "roles/compute.networkUser"
  member     = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    google_compute_subnetwork.pga_subnet,
  ]
}

resource "google_compute_router" "pga_router" {
  count   = var.enable_network_pga ? 1 : 0
  project = var.project_id
  name    = "kc-ai-pga-router-${var.region}"
  region  = var.region
  network = google_compute_network.pga_vpc[0].id
}

resource "google_compute_router_nat" "pga_nat" {
  count                              = var.enable_network_pga ? 1 : 0
  project                            = var.project_id
  name                               = "kc-ai-pga-nat-${var.region}"
  router                             = google_compute_router.pga_router[0].name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "LIST_OF_SUBNETWORKS"

  subnetwork {
    name                    = google_compute_subnetwork.pga_subnet[0].id
    source_ip_ranges_to_nat = ["ALL_IP_RANGES"]
  }

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

resource "google_billing_budget" "workshop_budget" {
  count           = var.enable_budget_alert && var.billing_account_id != "" ? 1 : 0
  billing_account = var.billing_account_id
  display_name    = "Knowledge Catalog & Conversational AI Workshop Budget"

  budget_filter {
    projects = ["projects/${var.project_id}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }

  threshold_rules {
    threshold_percent = 0.9
  }

  depends_on = [
    google_project_service.workshop_apis["billingbudgets.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 7. Optional Active Principal IAM Bindings (Zero Static Service Account Keys)
# ------------------------------------------------------------------------------

resource "google_project_iam_member" "active_principal_roles" {
  for_each = local.active_principal_roles
  project  = var.project_id
  role     = each.value
  member   = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
  ]
}
