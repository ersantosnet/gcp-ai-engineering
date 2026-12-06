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

variable "project_id" {
  description = "Target Google Cloud project ID."
  type        = string
}

variable "region" {
  description = "Region for the Cloud Composer 3 environment (default: us-central1)."
  type        = string
  default     = "us-central1"
}

variable "environment_name" {
  description = "Cloud Composer 3 environment name."
  type        = string
  default     = "lakehouse-composer3"
}

variable "image_version" {
  description = "Cloud Composer 3 software image version (default Airflow 2.11.1; set composer-3-airflow-3 for Airflow 3.x DAG versioning labs)."
  type        = string
  default     = "composer-3-airflow-2.11.1"
}

variable "environment_size" {
  description = "Composer 3 managed environment size tier."
  type        = string
  default     = "ENVIRONMENT_SIZE_SMALL"

  validation {
    condition     = contains(["ENVIRONMENT_SIZE_SMALL", "ENVIRONMENT_SIZE_MEDIUM", "ENVIRONMENT_SIZE_LARGE"], var.environment_size)
    error_message = "environment_size must be ENVIRONMENT_SIZE_SMALL, ENVIRONMENT_SIZE_MEDIUM, or ENVIRONMENT_SIZE_LARGE."
  }
}

variable "enable_private_environment" {
  description = "Run the Cloud Composer 3 environment in Private IP mode."
  type        = bool
  default     = true
}

variable "enable_data_lineage" {
  description = "Enable automatic OpenLineage / Cloud Data Lineage emission from Airflow tasks to Knowledge Catalog."
  type        = bool
  default     = true
}

variable "network" {
  description = "Optional custom VPC network ID when attaching Composer 3 tasks to a private VPC."
  type        = string
  default     = ""
}

variable "subnetwork" {
  description = "Optional Private Google Access subnetwork ID matching network."
  type        = string
  default     = ""
}

variable "worker_service_account_id" {
  description = "Account ID for the dedicated least-privilege Composer 3 runtime service account (zero static keys)."
  type        = string
  default     = "lakehouse-composer3-sa"
}

variable "lakehouse_catalog_name" {
  description = "Lakehouse Iceberg REST catalog name injected as an Airflow environment variable."
  type        = string
  default     = "lakehouse_catalog"
}

variable "lakehouse_bucket_name" {
  description = "Regional GCS lakehouse bucket name injected as an Airflow environment variable."
  type        = string
  default     = ""
}

variable "bq_dataset_id" {
  description = "Regional BigQuery workshop dataset ID injected as an Airflow environment variable."
  type        = string
  default     = "lakehouse_workshop"
}

variable "labels" {
  description = "Resource labels applied to the Cloud Composer 3 environment."
  type        = map(string)
  default     = {}
}
