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

output "project_id" {
  description = "Targeted Google Cloud project ID."
  value       = var.project_id
}

output "region" {
  description = "Regional location for Cloud Storage, Cloud DLP v2, and Regional Model Armor."
  value       = var.region
}

output "bq_location" {
  description = "BigQuery dataset and Cloud Resource connection location."
  value       = var.bq_location
}

output "gcs_bucket_name" {
  description = "Org-Policy-compliant GCS bucket name for multimodal workshop assets."
  value       = google_storage_bucket.workshop_assets.name
}

output "gcs_bucket_uri" {
  description = "GCS URI prefix for workshop multimodal assets."
  value       = "gs://${google_storage_bucket.workshop_assets.name}"
}

output "bigquery_dataset_id" {
  description = "BigQuery dataset ID (managed when manage_shared_datasets = true)."
  value       = var.manage_shared_datasets ? google_bigquery_dataset.workshop[0].dataset_id : var.bq_dataset_id
}

output "bigquery_connection_id" {
  description = "Short connection ID for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.bq_ai_conn.connection_id
}

output "bigquery_connection_name" {
  description = "Fully qualified resource name for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.bq_ai_conn.name
}

output "bigquery_connection_service_account" {
  description = "Google-managed service account email for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.bq_ai_conn.cloud_resource[0].service_account_id
}

output "dlp_deidentify_template_name" {
  description = "Full regional Cloud DLP v2 de-identification template resource name (empty when create_safety_templates = false)."
  value       = var.create_safety_templates ? google_data_loss_prevention_deidentify_template.bq_ai_dlp[0].name : ""
}

output "model_armor_template_id" {
  description = "Hyphenated AIP-122 Regional Model Armor template ID provisioned via Python SDK in bootstrap_bigquery_ai.py."
  value       = var.model_armor_template_id
}

output "spark_vpc_network_id" {
  description = "Optional Private Google Access Spark VPC network ID (empty when enable_spark_network = false)."
  value       = var.enable_spark_network ? google_compute_network.spark_vpc[0].id : ""
}

output "spark_subnetwork_uri" {
  description = "Optional Private Google Access Spark subnetwork URI (empty when enable_spark_network = false)."
  value       = var.enable_spark_network ? "projects/${var.project_id}/regions/${var.region}/subnetworks/${google_compute_subnetwork.spark_subnet[0].name}" : ""
}
