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

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 8.0.0"
    }
  }
}

locals {
  federation_apis = toset([
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "biglake.googleapis.com",
  ])

  use_unity = var.unity_instance_name != "" && var.unity_catalog_name != ""
  use_glue  = !local.use_unity && var.glue_aws_region != "" && var.glue_aws_role_arn != "" && var.glue_warehouse != ""
}

resource "google_project_service" "federation_apis" {
  for_each                   = local.federation_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# Regional Secret Manager container co-located in var.region (us-central1) to match the
# Lakehouse federated catalog primary_location (avoids Break-It 07.1 location mismatch).
# Secret version payloads are uploaded out-of-band so credentials never enter Terraform state.
resource "google_secret_manager_regional_secret" "federation_credentials" {
  project         = var.project_id
  location        = var.region
  secret_id       = var.regional_secret_id
  labels          = var.labels
  deletion_policy = "DELETE"

  depends_on = [
    google_project_service.federation_apis["secretmanager.googleapis.com"],
  ]
}

# Keyless Workload Identity Federation pool for Borderless Lakehouse & SAP BDC zero-copy publish.
resource "google_iam_workload_identity_pool" "borderless" {
  project                   = var.project_id
  workload_identity_pool_id = var.workload_identity_pool_id
  display_name              = "Lakehouse Borderless WIF Pool"
  description               = "Keyless Workload Identity Federation pool for cross-cloud Iceberg REST, Delta Sharing, and SAP BDC publish."
  deletion_policy           = "DELETE"

  depends_on = [
    google_project_service.federation_apis["iam.googleapis.com"],
    google_project_service.federation_apis["sts.googleapis.com"],
  ]
}

resource "google_iam_workload_identity_pool_provider" "oidc" {
  count                              = var.oidc_issuer_uri != "" ? 1 : 0
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.borderless.workload_identity_pool_id
  workload_identity_pool_provider_id = "borderless-oidc-provider"
  display_name                       = "Borderless OIDC Provider"
  description                        = "OIDC Workload Identity provider for SAP BDC, Databricks, Snowflake Horizon, or Entra ID."
  attribute_condition                = var.oidc_attribute_condition
  deletion_policy                    = "DELETE"

  attribute_mapping = {
    "google.subject" = "assertion.sub"
  }

  oidc {
    issuer_uri        = var.oidc_issuer_uri
    allowed_audiences = length(var.oidc_allowed_audiences) > 0 ? var.oidc_allowed_audiences : null
  }
}

resource "google_iam_workload_identity_pool_provider" "aws" {
  count                              = var.aws_account_id != "" ? 1 : 0
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.borderless.workload_identity_pool_id
  workload_identity_pool_provider_id = "borderless-aws-provider"
  display_name                       = "Borderless AWS Provider"
  description                        = "Keyless AWS Workload Identity provider for AWS Glue and S3 borderless federation."
  deletion_policy                    = "DELETE"

  attribute_mapping = {
    "google.subject"  = "assertion.arn"
    "attribute.aws"   = "assertion.account"
    "attribute.roles" = "assertion.arn.extract('assumed-role/{role}/')"
  }

  aws {
    account_id = var.aws_account_id
  }
}

# Dedicated keyless service account (never receives static credentials).
resource "google_service_account" "federation_reader" {
  project      = var.project_id
  account_id   = var.federation_service_account_id
  display_name = "Lakehouse Borderless Federation SA"
  description  = "Keyless service account for Borderless Lakehouse federation and SAP BDC zero-copy data product publish."

  depends_on = [
    google_project_service.federation_apis["iam.googleapis.com"],
  ]
}

resource "google_secret_manager_regional_secret_iam_member" "secret_accessor" {
  project   = var.project_id
  location  = var.region
  secret_id = google_secret_manager_regional_secret.federation_credentials.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.federation_reader.email}"
}

resource "google_storage_bucket_iam_member" "sap_publish_bucket_viewer" {
  count  = var.lakehouse_bucket_id != "" ? 1 : 0
  bucket = var.lakehouse_bucket_id
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.federation_reader.email}"
}

# Optional federated Lakehouse Iceberg REST catalog skeleton (hashicorp/google 8.12.0 GA).
resource "google_biglake_iceberg_catalog" "federated" {
  count            = var.enable_federated_catalog && (local.use_unity || local.use_glue) ? 1 : 0
  project          = var.project_id
  name             = var.federated_catalog_name
  catalog_type     = "CATALOG_TYPE_FEDERATED"
  primary_location = var.region
  description      = "Opt-in Borderless Lakehouse federated catalog mirroring remote metadata into ${var.region}."
  deletion_policy  = "DELETE"

  federated_catalog_options {
    secret_name = google_secret_manager_regional_secret.federation_credentials.name

    dynamic "unity_catalog_info" {
      for_each = local.use_unity ? [1] : []
      content {
        instance_name = var.unity_instance_name
        catalog_name  = var.unity_catalog_name
      }
    }

    dynamic "glue_catalog_info" {
      for_each = local.use_glue ? [1] : []
      content {
        aws_region   = var.glue_aws_region
        aws_role_arn = var.glue_aws_role_arn
        warehouse    = var.glue_warehouse
      }
    }
  }

  depends_on = [
    google_project_service.federation_apis["biglake.googleapis.com"],
    google_secret_manager_regional_secret.federation_credentials,
  ]
}
