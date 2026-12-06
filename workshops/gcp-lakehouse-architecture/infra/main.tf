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
  lakehouse_bucket_name = var.lakehouse_bucket_name != "" ? var.lakehouse_bucket_name : "${var.project_id}-lakehouse-ws"

  effective_catalog_name = var.lakehouse_catalog_type == "CATALOG_TYPE_GCS_BUCKET" ? local.lakehouse_bucket_name : var.lakehouse_catalog_id

  # 17 core Google Cloud APIs for the regional us-central1 Lakehouse spine.
  # disable_on_destroy = false ensures destroying this workshop never breaks
  # sibling APIs in a shared development project.
  core_workshop_apis = toset([
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "biglake.googleapis.com",
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "geminidataanalytics.googleapis.com",
    "storage.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "aiplatform.googleapis.com",
    "secretmanager.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "serviceusage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])

  all_bq_datasets = merge(
    {
      workshop = {
        dataset_id    = var.bq_dataset_id
        friendly_name = "Google Cloud Lakehouse Architecture Workshop"
        description   = "Shared workshop tables, views, authorized routines, and governance demos in us-central1."
      }
    },
    {
      for tier, ds_id in var.bq_medallion_datasets : tier => {
        dataset_id    = ds_id
        friendly_name = "Lakehouse Medallion ${title(tier)} Dataset"
        description   = "Regional ${title(tier)} tier BigQuery and Lakehouse catalog dataset (${var.bq_location})."
      }
    }
  )

  # Least-privilege IAM roles for the Google-managed BigQuery Cloud Resource Connection SA
  # (zero static service account key resources anywhere in this repository).
  lakehouse_connection_project_roles = toset([
    "roles/aiplatform.user",
    "roles/biglake.viewer",
    "roles/serviceusage.serviceUsageConsumer",
  ])

  active_principal_roles = var.active_principal_member != "" ? toset([
    "roles/bigquery.admin",
    "roles/biglake.admin",
    "roles/storage.objectAdmin",
    "roles/dataplex.editor",
    "roles/datalineage.viewer",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.admin",
  ]) : toset([])
}

# Both providers enable user_project_override = true and billing_project = var.project_id
# so user ADC quota-project billing works cleanly across BigLake, Dataplex, DLP, and Model Armor.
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
# 1. Core API Enablement (Never disables shared project APIs on destroy)
# ------------------------------------------------------------------------------

resource "google_project_service" "workshop_apis" {
  for_each                   = local.core_workshop_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# ------------------------------------------------------------------------------
# 2. Org-Policy-Compliant HNS + UBLA + Enforced-PAP GCS Bucket & Managed Folders
# ------------------------------------------------------------------------------

resource "google_storage_bucket" "lakehouse" {
  project                     = var.project_id
  name                        = local.lakehouse_bucket_name
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_bucket
  labels                      = var.labels

  # Keep the Iceberg REST vended-credentials warehouse bucket flat UBLA by default:
  # BigLake downscoped tokens grant object-level permissions and omit storage.folders.create
  # during BigQuery 4-part CREATE TABLE P.C.N.T on HNS buckets. A companion HNS bucket
  # (`google_storage_bucket.lakehouse_hns`) is provisioned below for atomic-rename workloads.
  hierarchical_namespace {
    enabled = var.enable_catalog_bucket_hns
  }

  soft_delete_policy {
    retention_duration_seconds = var.bucket_soft_delete_seconds
  }

  dynamic "retention_policy" {
    for_each = var.bucket_retention_period_seconds > 0 ? [var.bucket_retention_period_seconds] : []
    content {
      is_locked        = false
      retention_period = tostring(retention_policy.value)
    }
  }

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

resource "google_storage_managed_folder" "medallion" {
  for_each        = var.managed_folder_prefixes
  bucket          = google_storage_bucket.lakehouse.name
  name            = each.value
  force_destroy   = true
  deletion_policy = "DELETE"
}

resource "google_storage_bucket" "lakehouse_hns" {
  project                     = var.project_id
  name                        = "${local.lakehouse_bucket_name}-hns"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_bucket
  labels                      = merge(var.labels, { storage_layout = "hns" })

  hierarchical_namespace {
    enabled = true
  }

  soft_delete_policy {
    retention_duration_seconds = var.bucket_soft_delete_seconds
  }

  depends_on = [
    google_project_service.workshop_apis["storage.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 3. Co-Located Regional BigQuery Datasets & Cloud Resource Connection
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "lakehouse" {
  for_each                   = var.manage_shared_datasets ? local.all_bq_datasets : {}
  project                    = var.project_id
  dataset_id                 = each.value.dataset_id
  location                   = var.bq_location
  friendly_name              = each.value.friendly_name
  description                = each.value.description
  storage_billing_model      = var.bq_storage_billing_model
  delete_contents_on_destroy = true
  labels                     = merge(var.labels, { tier = each.key })

  depends_on = [
    google_project_service.workshop_apis["bigquery.googleapis.com"],
  ]
}

resource "google_bigquery_connection" "lakehouse_conn" {
  project       = var.project_id
  connection_id = var.bq_connection_id
  location      = var.bq_location
  friendly_name = "Lakehouse Architecture Cloud Resource Connection"
  description   = "Google-managed Cloud Resource connection for Lakehouse tables, Object Tables, and remote Gemini Enterprise Agent Platform models."

  cloud_resource {}

  depends_on = [
    google_project_service.workshop_apis["bigqueryconnection.googleapis.com"],
    google_project_service.workshop_apis["aiplatform.googleapis.com"],
  ]
}

resource "time_sleep" "wait_lakehouse_conn_sa" {
  create_duration = "30s"

  triggers = {
    connection_sa = google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id
  }

  depends_on = [
    google_bigquery_connection.lakehouse_conn,
  ]
}

resource "google_project_iam_member" "lakehouse_conn_roles" {
  for_each = local.lakehouse_connection_project_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id}"

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    time_sleep.wait_lakehouse_conn_sa,
  ]
}

resource "google_storage_bucket_iam_member" "lakehouse_conn_bucket_user" {
  bucket = google_storage_bucket.lakehouse.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id}"

  depends_on = [
    time_sleep.wait_lakehouse_conn_sa,
  ]
}

resource "google_storage_bucket_iam_member" "lakehouse_conn_folder_admin" {
  count  = var.enable_catalog_bucket_hns ? 1 : 0
  bucket = google_storage_bucket.lakehouse.name
  role   = "roles/storage.folderAdmin"
  member = "serviceAccount:${google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id}"

  depends_on = [
    time_sleep.wait_lakehouse_conn_sa,
  ]
}

# ------------------------------------------------------------------------------
# 4. Lakehouse Iceberg REST Runtime Catalog (Verified in hashicorp/google 8.12.0)
# ------------------------------------------------------------------------------

resource "google_biglake_iceberg_catalog" "lakehouse" {
  count            = var.manage_biglake_catalog ? 1 : 0
  project          = var.project_id
  name             = local.effective_catalog_name
  catalog_type     = var.lakehouse_catalog_type
  credential_mode  = var.lakehouse_credential_mode
  default_location = var.lakehouse_catalog_type == "CATALOG_TYPE_BIGLAKE" ? "gs://${google_storage_bucket.lakehouse.name}" : null
  description      = "Regional Lakehouse Iceberg REST runtime catalog backed by ${google_storage_bucket.lakehouse.name} (${var.region})."
  deletion_policy  = "DELETE"

  depends_on = [
    google_project_service.workshop_apis["biglake.googleapis.com"],
    google_storage_bucket.lakehouse,
  ]
}

resource "time_sleep" "wait_biglake_vending_sa" {
  count           = var.manage_biglake_catalog && var.lakehouse_credential_mode == "CREDENTIAL_MODE_VENDED_CREDENTIALS" ? 1 : 0
  create_duration = "45s"

  triggers = {
    vending_sa = google_biglake_iceberg_catalog.lakehouse[0].biglake_service_account
  }

  depends_on = [
    google_biglake_iceberg_catalog.lakehouse,
  ]
}

resource "google_storage_bucket_iam_member" "biglake_vending_sa" {
  count  = var.manage_biglake_catalog && var.lakehouse_credential_mode == "CREDENTIAL_MODE_VENDED_CREDENTIALS" ? 1 : 0
  bucket = google_storage_bucket.lakehouse.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_biglake_iceberg_catalog.lakehouse[0].biglake_service_account}"

  depends_on = [
    time_sleep.wait_biglake_vending_sa,
  ]
}

resource "google_storage_bucket_iam_member" "biglake_vending_sa_folder_admin" {
  count  = var.enable_catalog_bucket_hns && var.manage_biglake_catalog && var.lakehouse_credential_mode == "CREDENTIAL_MODE_VENDED_CREDENTIALS" ? 1 : 0
  bucket = google_storage_bucket.lakehouse.name
  role   = "roles/storage.folderAdmin"
  member = "serviceAccount:${google_biglake_iceberg_catalog.lakehouse[0].biglake_service_account}"

  depends_on = [
    time_sleep.wait_biglake_vending_sa,
  ]
}

# Wait for Cloud Storage and Vertex AI IAM policy caches to observe newly granted
# roles on the connection and BigLake credential-vending service accounts before
# immediate bootstrap queries run.
resource "time_sleep" "wait_lakehouse_iam_propagation" {
  create_duration = "30s"

  triggers = {
    connection_sa = google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id
    vending_sa    = var.manage_biglake_catalog && var.lakehouse_credential_mode == "CREDENTIAL_MODE_VENDED_CREDENTIALS" ? google_biglake_iceberg_catalog.lakehouse[0].biglake_service_account : ""
    roles_hash    = join(",", sort(tolist(local.lakehouse_connection_project_roles)))
  }

  depends_on = [
    google_project_iam_member.lakehouse_conn_roles,
    google_storage_bucket_iam_member.lakehouse_conn_bucket_user,
    google_storage_bucket_iam_member.biglake_vending_sa,
  ]
}

resource "google_biglake_iceberg_namespace" "default" {
  count           = var.manage_biglake_catalog ? 1 : 0
  project         = var.project_id
  catalog         = google_biglake_iceberg_catalog.lakehouse[0].name
  namespace_id    = var.iceberg_namespace
  deletion_policy = "DELETE"
  properties = {
    workshop   = "gcp-lakehouse-architecture"
    managed_by = "terraform"
  }
}

# ------------------------------------------------------------------------------
# 5. Regional Safety Template (Cloud DLP v2 in TF; Model Armor via Python SDK)
# ------------------------------------------------------------------------------

resource "google_data_loss_prevention_deidentify_template" "lakehouse_dlp" {
  count           = var.create_safety_templates ? 1 : 0
  parent          = "projects/${var.project_id}/locations/${var.region}"
  template_id     = var.dlp_deidentify_template_id
  display_name    = "Lakehouse Workshop PII De-Identification Template"
  description     = "Replaces detected PII infoTypes with [INFO_TYPE] tokens strictly before Regional Model Armor screening."
  deletion_policy = "DELETE"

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

# Safety & Model Armor Isolation Contract:
# - The Regional Model Armor template (`lakehouse-workshop-ma-guard`) is created idempotently
#   via `modelarmor_v1.ModelArmorClient` against `modelarmor.<region>.rep.googleapis.com` in
#   `infra/bootstrap_lakehouse.py`, tracked in `lakehouse_lab.ledger`, and removed cleanly by
#   `infra/teardown_lakehouse.py`.
# - Project-wide Model Armor floor settings are NEVER created or modified by Terraform or CLI scripts.

# ------------------------------------------------------------------------------
# 6. Optional Core Knowledge Catalog Resources (Off by Default; Ledger-Managed)
# ------------------------------------------------------------------------------

resource "google_dataplex_entry_group" "lakehouse_core" {
  count           = var.create_knowledge_catalog_core ? 1 : 0
  project         = var.project_id
  location        = var.region
  entry_group_id  = "lakehouse-workshop-entries"
  display_name    = "Lakehouse Workshop Entry Group"
  description     = "Logical governance entry group for Google Cloud Lakehouse Architecture workshop assets."
  labels          = var.labels
  deletion_policy = "DELETE"

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
  ]
}

resource "google_dataplex_aspect_type" "medallion_tier" {
  count           = var.create_knowledge_catalog_core ? 1 : 0
  project         = var.project_id
  location        = var.region
  aspect_type_id  = "lakehouse-medallion-tier"
  display_name    = "Lakehouse Medallion Tier"
  description     = "Classifies logical and hybrid Medallion assets by tier, domain owner, and SLA."
  labels          = var.labels
  deletion_policy = "DELETE"

  metadata_template = jsonencode({
    name = "LakehouseMedallionTier"
    type = "record"
    recordFields = [
      {
        name  = "tier"
        type  = "enum"
        index = 1
        enumValues = [
          { name = "BRONZE", index = 1 },
          { name = "SILVER", index = 2 },
          { name = "GOLD", index = 3 },
        ]
        constraints = { required = true }
      },
      {
        name  = "domain"
        type  = "string"
        index = 2
      },
      {
        name  = "certified"
        type  = "bool"
        index = 3
      },
    ]
  })

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 7. Optional Active Developer Principal IAM Bindings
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

# ------------------------------------------------------------------------------
# 8. Four Default-Off Opt-In Terraform Modules (enable_* = false by default)
# ------------------------------------------------------------------------------

module "spark_network" {
  count  = var.enable_spark_network ? 1 : 0
  source = "./modules/spark_network"

  project_id              = var.project_id
  region                  = var.region
  vpc_name                = var.spark_vpc_name
  subnet_name             = var.spark_subnet_name
  subnet_cidr             = var.spark_subnet_cidr
  enable_secure_web_proxy = var.enable_secure_web_proxy
  labels                  = var.labels
}

module "org_hierarchy" {
  count  = var.enable_org_hierarchy ? 1 : 0
  source = "./modules/org_hierarchy"

  project_id                = var.project_id
  project_number            = var.project_number
  organization_id           = var.organization_id
  billing_account_id        = var.billing_account_id
  create_folders            = var.org_hierarchy_create_folders
  create_custom_constraints = var.org_hierarchy_create_custom_constraints
  create_pam_entitlement    = var.org_hierarchy_create_pam_entitlement
  pam_eligible_principals   = var.pam_eligible_principals
  pam_approver_principals   = var.pam_approver_principals
  create_vpc_sc_dry_run     = var.org_hierarchy_create_vpc_sc_dry_run
  labels                    = var.labels
}

module "composer3" {
  count  = var.enable_composer3 ? 1 : 0
  source = "./modules/composer3"

  project_id                 = var.project_id
  region                     = var.region
  environment_name           = var.composer3_environment_name
  image_version              = var.composer3_image_version
  enable_private_environment = var.composer3_enable_private_environment
  network                    = var.enable_spark_network ? module.spark_network[0].vpc_network_id : ""
  subnetwork                 = var.enable_spark_network ? module.spark_network[0].subnetwork_id : ""
  lakehouse_catalog_name     = local.effective_catalog_name
  lakehouse_bucket_name      = google_storage_bucket.lakehouse.name
  bq_dataset_id              = var.bq_dataset_id
  labels                     = var.labels
}

module "cross_cloud_federation" {
  count  = var.enable_cross_cloud_federation ? 1 : 0
  source = "./modules/cross_cloud_federation"

  project_id          = var.project_id
  region              = var.region
  oidc_issuer_uri     = var.federation_oidc_issuer_uri
  aws_account_id      = var.federation_aws_account_id
  lakehouse_bucket_id = google_storage_bucket.lakehouse.name
  labels              = var.labels
}
