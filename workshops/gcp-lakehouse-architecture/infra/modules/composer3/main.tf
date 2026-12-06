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
  composer_worker_roles = toset([
    "roles/composer.worker",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataEditor",
    "roles/biglake.viewer",
    "roles/storage.objectUser",
    "roles/dataplex.viewer",
    "roles/datalineage.producer",
  ])
}

resource "google_project_service" "composer_api" {
  project                    = var.project_id
  service                    = "composer.googleapis.com"
  disable_dependent_services = false
  disable_on_destroy         = false
}

# Dedicated least-privilege runtime identity (never uses static credentials).
resource "google_service_account" "composer_worker" {
  project      = var.project_id
  account_id   = var.worker_service_account_id
  display_name = "Lakehouse Cloud Composer 3 Worker SA"
  description  = "Least-privilege runtime service account for Managed Service for Apache Airflow (Composer 3) workshop DAGs."
}

resource "google_project_iam_member" "composer_worker_roles" {
  for_each = local.composer_worker_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.composer_worker.email}"
}

resource "google_composer_environment" "lakehouse" {
  project         = var.project_id
  name            = var.environment_name
  region          = var.region
  labels          = var.labels
  deletion_policy = "DELETE"

  config {
    environment_size           = var.environment_size
    enable_private_environment = var.enable_private_environment

    software_config {
      image_version = var.image_version

      env_variables = {
        GOOGLE_CLOUD_REGION = var.region
        BQ_LOCATION         = var.region
        BQ_DATASET          = var.bq_dataset_id
        LAKEHOUSE_CATALOG   = var.lakehouse_catalog_name
        GCS_BUCKET          = var.lakehouse_bucket_name
      }

      cloud_data_lineage_integration {
        enabled = var.enable_data_lineage
      }
    }

    node_config {
      service_account = google_service_account.composer_worker.email
      network         = var.network != "" ? var.network : null
      subnetwork      = var.subnetwork != "" ? var.subnetwork : null
    }
  }

  depends_on = [
    google_project_service.composer_api,
    google_project_iam_member.composer_worker_roles,
  ]
}
