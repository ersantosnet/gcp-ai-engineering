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
  description = "Target Google Cloud project ID for the BigQuery AI, ML & Unstructured Data workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary regional location for Cloud Storage, Cloud DLP v2, Regional Model Armor, and optional Spark networking."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery multi-region or region location for the workshop dataset and Cloud Resource connection (defaults to US)."
  type        = string
  default     = "US"
}

variable "bq_dataset_id" {
  description = "BigQuery dataset ID for workshop multi-industry tables, views, models, and indexes."
  type        = string
  default     = "bq_ai_workshop"
}

variable "bq_connection_id" {
  description = "BigQuery Cloud Resource connection ID used by remote models, Object Tables, and ObjectRef pipelines."
  type        = string
  default     = "bq_ai_conn"
}

variable "workshop_bucket_name" {
  description = "Optional override for the workshop multimodal assets GCS bucket (defaults to <project_id>-bq-ai-workshop)."
  type        = string
  default     = ""
}

variable "manage_shared_datasets" {
  description = "When true, Terraform manages the shared bq_ai_workshop BigQuery dataset lifecycle."
  type        = bool
  default     = true
}

variable "create_safety_templates" {
  description = "When true, Terraform provisions the regional Cloud DLP v2 de-identification template (bq-ai-workshop-dlp-deid)."
  type        = bool
  default     = true
}

variable "dlp_deidentify_template_id" {
  description = "Hyphenated AIP-122 ID for the regional Cloud DLP v2 de-identification template."
  type        = string
  default     = "bq-ai-workshop-dlp-deid"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,62}$", var.dlp_deidentify_template_id))
    error_message = "dlp_deidentify_template_id must be a lowercase hyphenated AIP-122 identifier."
  }
}

variable "model_armor_template_id" {
  description = "Hyphenated AIP-122 ID for the Regional Model Armor template (provisioned via Python SDK in bootstrap_bigquery_ai.py with ledger tracking)."
  type        = string
  default     = "bq-ai-workshop-ma-guard"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,62}$", var.model_armor_template_id))
    error_message = "model_armor_template_id must be a lowercase hyphenated AIP-122 identifier."
  }
}

variable "force_destroy_bucket" {
  description = "Allow Terraform destroy to delete non-empty ephemeral workshop GCS buckets."
  type        = bool
  default     = true
}

variable "enable_spark_network" {
  description = "Opt-in Private Google Access VPC, subnet, and Cloud NAT for Lesson 07.2 Spark stored procedure labs (defaults to false to avoid NAT charges)."
  type        = bool
  default     = false
}

variable "vpc_name" {
  description = "Custom VPC network name used only when enable_spark_network = true."
  type        = string
  default     = "bq-ai-spark-vpc"
}

variable "subnet_name" {
  description = "Private Google Access subnetwork name used only when enable_spark_network = true."
  type        = string
  default     = "bq-ai-spark-us-central1"
}

variable "subnet_cidr" {
  description = "IPv4 CIDR block for the optional Private Google Access Spark subnetwork."
  type        = string
  default     = "10.28.0.0/20"
}

variable "active_principal_member" {
  description = "Optional IAM principal (for example, user:analyst@example.com) granted workshop developer roles."
  type        = string
  default     = ""
}

variable "labels" {
  description = "Resource labels applied to workshop buckets, datasets, and optional networking resources."
  type        = map(string)
  default = {
    workshop   = "bigquery-ai-ml-bigframes"
    managed_by = "terraform"
  }
}
