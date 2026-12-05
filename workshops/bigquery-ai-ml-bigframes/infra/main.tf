# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

locals {
  workshop_bucket_name = var.workshop_bucket_name != "" ? var.workshop_bucket_name : "${var.project_id}-bq-ai-workshop"

  core_workshop_apis = toset([
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "biglake.googleapis.com",
    "aiplatform.googleapis.com",
    "documentai.googleapis.com",
    "translate.googleapis.com",
    "vision.googleapis.com",
    "speech.googleapis.com",
    "language.googleapis.com",
    "storage.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "dataplex.googleapis.com",
    "serviceusage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])

  optional_spark_apis = var.enable_spark_network ? toset([
    "compute.googleapis.com",
    "dataproc.googleapis.com",
  ]) : toset([])

  workshop_apis = setunion(local.core_workshop_apis, local.optional_spark_apis)

  # Least-privilege IAM roles for the Google-managed BigQuery Cloud Resource Connection SA:
  # - roles/aiplatform.user: Vertex AI Gemini, embeddings, TabFM, TimesFM, and endpoint calls.
  # - roles/documentai.editor: Required for first-run `bq-created-layout-parser` auto-provisioning
  #   in `AI.PARSE_DOCUMENT`; downgrade to `roles/documentai.viewer` in steady-state production.
  # - roles/cloudtranslate.user: Required for Lesson 02.4 remote-model `ML.TRANSLATE` over
  #   `CLOUD_AI_TRANSLATE_V3` (scalar `AI.TRANSLATE` uses end-user credentials with no connection).
  # - roles/serviceusage.serviceUsageConsumer: Required by Cloud AI remote models (Lesson 02.4
  #   Cloud Translation / Vision / Speech / Natural Language) so the connection SA can consume
  #   enabled APIs on the billing project.
  # - roles/storage.objectViewer & roles/storage.objectUser: GCS Object Tables, ObjectRef reads,
  #   and multimodal/model export write labs without static service account JSON keys.
  bq_ai_connection_roles = toset([
    "roles/aiplatform.user",
    "roles/documentai.editor",
    "roles/cloudtranslate.user",
    "roles/serviceusage.serviceUsageConsumer",
    "roles/storage.objectViewer",
    "roles/storage.objectUser",
  ])

  active_principal_roles = var.active_principal_member != "" ? toset([
    "roles/bigquery.admin",
    "roles/storage.objectAdmin",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.admin",
    "roles/dataplex.viewer",
  ]) : toset([])
}

# Both providers set user_project_override = true and billing_project = var.project_id
# so user ADC quota-project billing succeeds for DLP, Model Armor, and Dataplex APIs.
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
# 1. API Activation (Never disables shared project services on destroy)
# ------------------------------------------------------------------------------

resource "google_project_service" "workshop_apis" {
  for_each                   = local.workshop_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# ------------------------------------------------------------------------------
# 2. Org-Policy-Compliant Multimodal Assets GCS Bucket (No Static SA Keys)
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
      matches_prefix = ["tmp/", "exports/"]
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
# 3. BigQuery Dataset & Cloud Resource Connection (`bq_ai_conn`)
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "workshop" {
  count                      = var.manage_shared_datasets ? 1 : 0
  project                    = var.project_id
  dataset_id                 = var.bq_dataset_id
  location                   = var.bq_location
  friendly_name              = "BigQuery AI, ML & Unstructured Data Workshop"
  description                = "Multi-industry tables, multimodal ObjectRef views, BQML models, and vector/AI indexes."
  delete_contents_on_destroy = true
  labels                     = var.labels

  depends_on = [
    google_project_service.workshop_apis["bigquery.googleapis.com"],
  ]
}

resource "google_bigquery_connection" "bq_ai_conn" {
  project       = var.project_id
  connection_id = var.bq_connection_id
  location      = var.bq_location
  friendly_name = "BigQuery AI & Multimodal Cloud Resource Connection"
  description   = "Google-managed Cloud Resource connection for Vertex AI remote models, Document AI, Translation, and GCS ObjectRef."

  cloud_resource {}

  depends_on = [
    google_project_service.workshop_apis["bigqueryconnection.googleapis.com"],
    google_project_service.workshop_apis["aiplatform.googleapis.com"],
  ]
}

resource "time_sleep" "wait_bq_ai_conn_sa" {
  create_duration = "45s"

  triggers = {
    connection_sa = google_bigquery_connection.bq_ai_conn.cloud_resource[0].service_account_id
  }

  depends_on = [
    google_bigquery_connection.bq_ai_conn,
  ]
}

resource "google_project_iam_member" "bq_ai_conn_roles" {
  for_each = local.bq_ai_connection_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_bigquery_connection.bq_ai_conn.cloud_resource[0].service_account_id}"

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    time_sleep.wait_bq_ai_conn_sa,
  ]
}

# Wait for Vertex AI's IAM policy cache to observe newly granted roles (notably
# roles/aiplatform.user) on the bq_ai_conn service account before immediate live queries run.
resource "time_sleep" "wait_bq_ai_conn_iam_propagation" {
  create_duration = "60s"

  triggers = {
    connection_sa = google_bigquery_connection.bq_ai_conn.cloud_resource[0].service_account_id
    roles_hash    = join(",", sort(tolist(local.bq_ai_connection_roles)))
  }

  depends_on = [
    google_project_iam_member.bq_ai_conn_roles,
  ]
}

# ------------------------------------------------------------------------------
# 4. Regional Safety Templates (Cloud DLP v2 in Terraform; Model Armor via SDK)
# ------------------------------------------------------------------------------

resource "google_data_loss_prevention_deidentify_template" "bq_ai_dlp" {
  count        = var.create_safety_templates ? 1 : 0
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_deidentify_template_id
  display_name = "BigQuery AI Workshop PII De-Identification Template"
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

# Governance & Regional Model Armor Note:
# - The Regional Model Armor template (`bq-ai-workshop-ma-guard`) is idempotently provisioned
#   via the Python SDK (`modelarmor_v1.ModelArmorClient` targeting
#   `modelarmor.<region>.rep.googleapis.com`) in `infra/bootstrap_bigquery_ai.py`, tracked in
#   `bq_ai_lab.ledger`, and deleted cleanly by `infra/teardown_bigquery_ai.py`.
# - Project-wide Model Armor floor settings are NEVER modified by Terraform or workshop scripts.

# ------------------------------------------------------------------------------
# 5. Optional Private Google Access Spark VPC & Cloud NAT (Disabled by Default)
# ------------------------------------------------------------------------------

resource "google_compute_network" "spark_vpc" {
  count                   = var.enable_spark_network ? 1 : 0
  project                 = var.project_id
  name                    = var.vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Opt-in Private Google Access VPC for BigQuery Spark stored procedure labs (Lesson 07.2)."

  depends_on = [
    google_project_service.workshop_apis["compute.googleapis.com"],
  ]
}

resource "google_compute_subnetwork" "spark_subnet" {
  count                    = var.enable_spark_network ? 1 : 0
  project                  = var.project_id
  name                     = var.subnet_name
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.spark_vpc[0].id
  private_ip_google_access = true
  description              = "Private Google Access subnet compatible with skipDefaultNetworkCreation and vmExternalIpAccess Org Policies."
}

resource "google_compute_firewall" "spark_internal_shuffle" {
  count         = var.enable_spark_network ? 1 : 0
  project       = var.project_id
  name          = "${var.vpc_name}-allow-internal-shuffle"
  network       = google_compute_network.spark_vpc[0].name
  direction     = "INGRESS"
  priority      = 1000
  description   = "Allow intra-subnet TCP/UDP/ICMP traffic for Spark stored procedure shuffle operations."
  source_ranges = [var.subnet_cidr]

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "icmp"
  }
}

resource "google_compute_router" "spark_router" {
  count   = var.enable_spark_network ? 1 : 0
  project = var.project_id
  name    = "${var.vpc_name}-router-${var.region}"
  region  = var.region
  network = google_compute_network.spark_vpc[0].id
}

resource "google_compute_router_nat" "spark_nat" {
  count                              = var.enable_spark_network ? 1 : 0
  project                            = var.project_id
  name                               = "${var.vpc_name}-nat-${var.region}"
  router                             = google_compute_router.spark_router[0].name
  region                             = google_compute_router.spark_router[0].region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}

# ------------------------------------------------------------------------------
# 6. Optional Active Developer Principal IAM Bindings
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
