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
  description = "Primary writable regional spine location (default: us-central1)."
  value       = var.region
}

output "bq_location" {
  description = "BigQuery location for writable workshop and Medallion datasets."
  value       = var.bq_location
}

output "regional_iceberg_rest_endpoint" {
  description = "Regional Lakehouse Apache Iceberg REST catalog endpoint for writable tables."
  value       = "https://biglake.${var.region}.rep.googleapis.com/iceberg/v1/restcatalog"
}

output "public_dataset_warehouses" {
  description = "Read-only US Borderless Lakehouse public dataset Iceberg warehouses (zero-setup exploration)."
  value = {
    lakehouse_public_data = "gs://lakehouse-public-data"
    nyc_taxi_iceberg      = "gs://biglake-public-nyc-taxi-iceberg"
  }
}

output "gcs_bucket_name" {
  description = "Org-Policy-compliant HNS+UBLA+enforced-PAP GCS lakehouse bucket name."
  value       = google_storage_bucket.lakehouse.name
}

output "gcs_bucket_uri" {
  description = "GCS URI prefix for the writable lakehouse bucket."
  value       = "gs://${google_storage_bucket.lakehouse.name}"
}

output "managed_folders" {
  description = "Created GCS Managed Folder names inside the lakehouse bucket."
  value       = sort([for f in google_storage_managed_folder.medallion : f.name])
}

output "bigquery_dataset_ids" {
  description = "Map of managed BigQuery dataset keys (workshop, bronze, silver, gold) to dataset IDs."
  value = var.manage_shared_datasets ? {
    for k, ds in google_bigquery_dataset.lakehouse : k => ds.dataset_id
  } : {}
}

output "bigquery_connection_id" {
  description = "Short connection ID for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.lakehouse_conn.connection_id
}

output "bigquery_connection_name" {
  description = "Fully qualified resource name for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.lakehouse_conn.name
}

output "bigquery_connection_service_account" {
  description = "Google-managed service account email for the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.lakehouse_conn.cloud_resource[0].service_account_id
}

output "biglake_iceberg_catalog_name" {
  description = "Lakehouse Iceberg REST runtime catalog name."
  value       = var.manage_biglake_catalog ? google_biglake_iceberg_catalog.lakehouse[0].name : local.effective_catalog_name
}

output "biglake_iceberg_catalog_storage_regions" {
  description = "Physical metadata storage regions reported by the Lakehouse Iceberg REST catalog."
  value       = var.manage_biglake_catalog ? google_biglake_iceberg_catalog.lakehouse[0].storage_regions : []
}

output "biglake_vending_service_account" {
  description = "Google-managed service account used for Iceberg REST credential vending (empty if disabled)."
  value       = var.manage_biglake_catalog ? google_biglake_iceberg_catalog.lakehouse[0].biglake_service_account : ""
}

output "biglake_default_namespace" {
  description = "Default Iceberg namespace inside the Lakehouse runtime catalog."
  value       = var.manage_biglake_catalog ? google_biglake_iceberg_namespace.default[0].namespace_id : var.iceberg_namespace
}

output "dlp_deidentify_template_name" {
  description = "Full regional Cloud DLP v2 de-identification template resource name (empty when create_safety_templates = false)."
  value       = var.create_safety_templates ? google_data_loss_prevention_deidentify_template.lakehouse_dlp[0].name : ""
}

output "model_armor_template_id" {
  description = "Hyphenated AIP-122 Regional Model Armor template ID managed via bootstrap_lakehouse.py and lakehouse_lab.ledger."
  value       = var.model_armor_template_id
}

output "spark_vpc_network_id" {
  description = "Opt-in Managed Spark VPC network ID (empty when enable_spark_network = false)."
  value       = var.enable_spark_network ? module.spark_network[0].vpc_network_id : ""
}

output "spark_subnetwork_uri" {
  description = "Opt-in Managed Spark Private Google Access subnetwork URI (empty when enable_spark_network = false)."
  value       = var.enable_spark_network ? module.spark_network[0].subnetwork_uri : ""
}

output "org_hierarchy_outputs" {
  description = "Outputs from the opt-in org_hierarchy module (null when enable_org_hierarchy = false)."
  value       = var.enable_org_hierarchy ? module.org_hierarchy[0] : null
}

output "composer3_environment_id" {
  description = "Opt-in Cloud Composer 3 environment ID (empty when enable_composer3 = false)."
  value       = var.enable_composer3 ? module.composer3[0].environment_id : ""
}

output "cross_cloud_federation_outputs" {
  description = "Outputs from the opt-in cross_cloud_federation module (null when enable_cross_cloud_federation = false)."
  value       = var.enable_cross_cloud_federation ? module.cross_cloud_federation[0] : null
}
