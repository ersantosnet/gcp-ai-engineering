# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

variable "project_id" {
  type        = string
  description = "Target Google Cloud project ID used for resource deployment and quota billing."
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "Regional location for GCS bucket, Cloud DLP v2 template, and optional networking."
}

variable "bq_location" {
  type        = string
  default     = "US"
  description = "BigQuery multi-region or regional location for the kc_ai_workshop dataset."
}

variable "bq_dataset_id" {
  type        = string
  default     = "kc_ai_workshop"
  description = "Project-owned BigQuery dataset holding the 4-vertical synthetic data mesh."
}

variable "bq_connection_id" {
  type        = string
  default     = "kc_ai_conn"
  description = "BigQuery Cloud Resource connection ID for BigLake Object Tables and Vertex AI."
}

variable "workshop_bucket_name" {
  type        = string
  default     = ""
  description = "Optional override for the workshop GCS bucket name (defaults to <project_id>-kc-ai-workshop)."
}

variable "force_destroy_bucket" {
  type        = bool
  default     = true
  description = "Allow terraform destroy to delete synthetic objects in the workshop GCS bucket."
}

variable "pubsub_topic_id" {
  type        = string
  default     = "kc-ai-metadata-feeds"
  description = "Pub/Sub topic receiving Knowledge Catalog metadataFeeds signature-only notifications."
}

variable "dlp_deidentify_template_id" {
  type        = string
  default     = "kc-ai-workshop-dlp-deid"
  description = "AIP-122 lowercase hyphenated ID for the regional Cloud DLP v2 de-identification template."
}

variable "create_safety_templates" {
  type        = bool
  default     = true
  description = "Provision the regional Cloud DLP v2 de-identification template (Model Armor uses the Python SDK)."
}

variable "manage_shared_datasets" {
  type        = bool
  default     = true
  description = "Manage the kc_ai_workshop BigQuery dataset in Terraform state."
}

variable "active_principal_member" {
  type        = string
  default     = ""
  description = "Optional IAM member (for example user:you@example.com) granted least-privilege workshop roles."
}

variable "billing_account_id" {
  type        = string
  default     = ""
  description = "Optional Cloud Billing account ID (used only when enable_budget_alert = true)."
}

variable "monthly_budget_usd" {
  type        = number
  default     = 50
  description = "Optional monthly budget alert amount in USD when enable_budget_alert = true."
}

variable "vpc_name" {
  type        = string
  default     = "kc-ai-pga-vpc"
  description = "VPC name created only when enable_network_pga = true."
}

variable "subnet_name" {
  type        = string
  default     = "kc-ai-pga-subnet"
  description = "Private Google Access subnet name created only when enable_network_pga = true."
}

variable "subnet_cidr" {
  type        = string
  default     = "10.42.0.0/24"
  description = "RFC 1918 CIDR range for the optional Private Google Access subnet."
}

variable "labels" {
  type = map(string)
  default = {
    workshop   = "knowledge-catalog-conversational-ai"
    managed_by = "terraform"
  }
  description = "Resource labels applied across workshop infrastructure for FinOps attribution."
}

# ------------------------------------------------------------------------------
# Optional Costly or Licensed Platform Flags (ALL default = false)
# ------------------------------------------------------------------------------

variable "enable_alloydb" {
  type        = bool
  default     = false
  description = "Opt-in toggle for AlloyDB for PostgreSQL API enablement (QueryData / dual-AlloyDB labs)."
}

variable "enable_cloud_sql" {
  type        = bool
  default     = false
  description = "Opt-in toggle for Cloud SQL Admin API enablement (QueryData PostgreSQL/MySQL labs)."
}

variable "enable_spanner" {
  type        = bool
  default     = false
  description = "Opt-in toggle for Cloud Spanner API enablement (QueryData GoogleSQL labs)."
}

variable "enable_looker_bridge" {
  type        = bool
  default     = false
  description = "Opt-in toggle for Looker Core API enablement (requires separate Looker Core license)."
}

variable "enable_vertex_ai_search" {
  type        = bool
  default     = false
  description = "Opt-in toggle for optional Discovery Engine / Vertex AI Search datastore APIs."
}

variable "enable_budget_alert" {
  type        = bool
  default     = false
  description = "Opt-in toggle to provision a Cloud Billing budget alert (requires billing_account_id)."
}

variable "enable_network_pga" {
  type        = bool
  default     = false
  description = "Opt-in toggle to provision a Private Google Access VPC and Cloud NAT."
}
