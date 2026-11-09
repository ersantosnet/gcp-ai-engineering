output "project_id" {
  description = "Provisioned or targeted Google Cloud project ID."
  value       = local.effective_project_id
}

output "region" {
  description = "Primary region for Managed Service for Apache Spark."
  value       = var.region
}

output "gpu_region" {
  description = "Configured region for L4 GPU Spark workloads."
  value       = var.gpu_region
}

output "vpc_network_id" {
  description = "Custom VPC network self-link/ID."
  value       = google_compute_network.spark_vpc.id
}

output "primary_subnetwork_uri" {
  description = "Subnetwork URI passed to ManagedSparkSession, Serverless Batches, and GCE GPU clusters."
  value       = "projects/${local.effective_project_id}/regions/${var.region}/subnetworks/${google_compute_subnetwork.spark_primary.name}"
}

output "gpu_subnetwork_uri" {
  description = "GPU subnetwork URI in gpu_region."
  value = (
    local.separate_gpu_region
    ? "projects/${local.effective_project_id}/regions/${var.gpu_region}/subnetworks/${google_compute_subnetwork.spark_gpu_secondary[0].name}"
    : "projects/${local.effective_project_id}/regions/${var.region}/subnetworks/${google_compute_subnetwork.spark_primary.name}"
  )
}

output "gcs_staging_bucket" {
  description = "GCS bucket for Spark staging, dependencies, and venv-pack archives."
  value       = google_storage_bucket.staging.name
}

output "gcs_lakehouse_bucket" {
  description = "GCS bucket backing the writable BigLake Iceberg REST catalog and Delta Lake tables."
  value       = google_storage_bucket.lakehouse.name
}

output "biglake_iceberg_catalog_name" {
  description = "Provisioned BigLake Iceberg REST catalog identifier (GCS bucket catalog)."
  value       = google_biglake_iceberg_catalog.lakehouse.name
}

output "biglake_spark_catalog_alias" {
  description = "Spark SQL Iceberg REST catalog alias configured in spark_ml_lab (spark.sql.catalog.<alias>)."
  value       = var.biglake_spark_catalog_alias
}

output "biglake_spark_warehouse_uri" {
  description = "Spark SQL warehouse URI for spark.sql.catalog.project_lakehouse.warehouse."
  value       = "gs://${google_storage_bucket.lakehouse.name}"
}

output "bigquery_dataset_id" {
  description = "BigQuery dataset ID for workshop tables and stored procedures."
  value       = google_bigquery_dataset.workshop.dataset_id
}

output "bigquery_spark_connection_name" {
  description = "Fully qualified BigQuery Spark connection resource name."
  value       = google_bigquery_connection.spark_connection.name
}

output "bigquery_spark_connection_sa" {
  description = "Google-managed service account email associated with the BigQuery Spark connection."
  value       = google_bigquery_connection.spark_connection.spark[0].service_account_id
}

output "spark_workload_service_account_email" {
  description = "Optional dedicated Spark workload service account email (empty when create_workload_sa = false)."
  value       = var.create_workload_sa ? google_service_account.spark_workload[0].email : ""
}
