variable "project_id" {
  description = "Target Google Cloud project ID for the Apache Spark ML workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "project_name" {
  description = "Human-readable display name used when create_project = true."
  type        = string
  default     = "GCP AI Eng Spark ML"
}

variable "create_project" {
  description = "When true, create a new google_project before enabling APIs and provisioning resources."
  type        = bool
  default     = false
}

variable "folder_id" {
  description = "Optional parent folder ID (e.g., folders/1234567890 or numeric ID) when create_project = true."
  type        = string
  default     = ""
}

variable "org_id" {
  description = "Optional organization ID when create_project = true and folder_id is empty."
  type        = string
  default     = ""
}

variable "billing_account" {
  description = "Optional billing account ID (e.g., 012345-6789AB-CDEF01) linked when create_project = true."
  type        = string
  default     = ""
}

variable "region" {
  description = "Primary Google Cloud region for Managed Spark sessions, batches, and regional buckets."
  type        = string
  default     = "us-central1"
}

variable "gpu_region" {
  description = "Google Cloud region for L4 GPU Serverless Spark batches and 3.0-ml-ubuntu24 clusters."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery multi-region or region location for the spark_ml_workshop dataset and Spark connection."
  type        = string
  default     = "US"
}

variable "vpc_name" {
  description = "Custom VPC network name (avoids dependency on a default VPC under skipDefaultNetworkCreation)."
  type        = string
  default     = "spark-ml-vpc"
}

variable "subnet_name" {
  description = "Primary subnetwork name with Private Google Access enabled for Managed Spark."
  type        = string
  default     = "spark-ml-us-central1"
}

variable "subnet_cidr" {
  description = "Primary IPv4 CIDR block for the Managed Spark subnetwork."
  type        = string
  default     = "10.24.0.0/20"
}

variable "gpu_subnet_cidr" {
  description = "IPv4 CIDR block for the secondary GPU subnetwork when gpu_region != region."
  type        = string
  default     = "10.25.0.0/20"
}

variable "staging_bucket_name" {
  description = "Optional override for the Managed Spark staging/dependencies GCS bucket (defaults to <project_id>-spark-staging)."
  type        = string
  default     = ""
}

variable "lakehouse_bucket_name" {
  description = "Optional override for the writable BigLake Iceberg & Delta Lake GCS bucket (defaults to <project_id>-lakehouse)."
  type        = string
  default     = ""
}

variable "bq_dataset_id" {
  description = "BigQuery dataset ID for native tables, VECTOR_SEARCH indexes, and Spark Stored Procedures."
  type        = string
  default     = "spark_ml_workshop"
}

variable "bq_spark_connection_id" {
  description = "BigQuery Spark connection ID used by OPTIONS(engine='SPARK') stored procedures."
  type        = string
  default     = "spark-lakehouse-conn"
}

variable "biglake_spark_catalog_alias" {
  description = "Logical Spark SQL catalog alias mapped to the BigLake Iceberg REST catalog."
  type        = string
  default     = "project_lakehouse"
}

variable "create_workload_sa" {
  description = "Opt-in creation of a dedicated spark-workload-sa service account (defaults to false for ADC-first execution)."
  type        = bool
  default     = false
}

variable "workload_sa_id" {
  description = "Account ID for the optional dedicated Spark workload service account."
  type        = string
  default     = "spark-workload-sa"
}

variable "active_principal_member" {
  description = "Optional IAM principal (e.g., user:alice@example.com) granted roles/mcp.toolUser and workshop developer roles."
  type        = string
  default     = ""
}

variable "force_destroy_storage" {
  description = "Allow Terraform destroy / workshop teardown to remove non-empty workshop buckets and datasets."
  type        = bool
  default     = true
}

variable "labels" {
  description = "Resource labels applied to buckets, datasets, and workshop infrastructure."
  type        = map(string)
  default = {
    workshop   = "apache-spark-ml"
    managed_by = "terraform"
  }
}
