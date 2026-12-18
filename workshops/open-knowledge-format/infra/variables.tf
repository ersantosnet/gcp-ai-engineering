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

  validation {
    condition = (
      var.project_id != "your-gcp-project-id" &&
      can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    )
    error_message = "Set project_id in terraform.tfvars to a real Google Cloud project ID (6-30 lowercase letters, digits, or hyphens; must not be the placeholder \"your-gcp-project-id\")."
  }
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "Regional location for GCS, Knowledge Catalog EntryGroup/AspectType, Cloud DLP v2, and notebook networking."
}

variable "bq_location" {
  type        = string
  default     = "US"
  description = "BigQuery multi-region or regional location for the okf_workshop dataset."
}

variable "bq_dataset_id" {
  type        = string
  default     = "okf_workshop"
  description = "Project-owned BigQuery dataset holding synthetic Acme Retail tables (7-day table TTL)."
}

variable "entry_group_id" {
  type        = string
  default     = "okf-retail-v03"
  description = "Uniform hyphenated Knowledge Catalog EntryGroup ID for GA Path A OKF v0.3 concepts."

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,61}[a-z0-9]$", var.entry_group_id))
    error_message = "entry_group_id must use lowercase letters, digits, and hyphens (2-63 characters, starting with a letter)."
  }
}

variable "aspect_type_id" {
  type        = string
  default     = "okf-concept-v03"
  description = "Uniform hyphenated Knowledge Catalog AspectType ID preserving OKF v0.3 provenance, trust, freshness, and lifecycle metadata."

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,61}[a-z0-9]$", var.aspect_type_id))
    error_message = "aspect_type_id must use lowercase letters, digits, and hyphens (2-63 characters, starting with a letter)."
  }
}

variable "pubsub_topic_id" {
  type        = string
  default     = "okf-metadata-feeds"
  description = "Pub/Sub topic receiving Knowledge Catalog metadataFeeds signature-only notifications."
}

variable "dlp_deidentify_template_id" {
  type        = string
  default     = "okf-workshop-dlp-deid"
  description = "AIP-122 lowercase hyphenated ID for the regional Cloud DLP v2 de-identification template."

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,62}$", var.dlp_deidentify_template_id))
    error_message = "dlp_deidentify_template_id must follow lowercase AIP-122 hyphen syntax."
  }
}

variable "workshop_bucket_name" {
  type        = string
  default     = ""
  description = "Optional override for the workshop GCS bucket name (defaults to <project_id>-okf-workshop)."
}

variable "force_destroy_bucket" {
  type        = bool
  default     = false
  description = "Opt-in toggle allowing terraform destroy to delete non-empty objects in the workshop GCS bucket (defaults to false for safety)."
}

variable "manage_shared_datasets" {
  type        = bool
  default     = true
  description = "Manage the okf_workshop BigQuery dataset in Terraform state."
}

variable "create_safety_templates" {
  type        = bool
  default     = true
  description = "Provision the regional Cloud DLP v2 de-identification template (Regional Model Armor is provisioned via the Python SDK)."
}

variable "active_principal_member" {
  type        = string
  default     = ""
  description = "Optional IAM member (for example user:you@example.com) granted least-privilege workshop roles plus subnet-scoped compute.networkUser."

  validation {
    condition = (
      var.active_principal_member == "" ||
      can(regex("^(user|serviceAccount|group):[^\\s]+@[^\\s]+$", var.active_principal_member))
    )
    error_message = "active_principal_member must be empty or a specific user:, serviceAccount:, or group: email principal (broad public principals are rejected)."
  }
}

variable "billing_account_id" {
  type        = string
  default     = ""
  description = "Optional Cloud Billing account ID used only when enable_budget_alert = true."
}

variable "monthly_budget_usd" {
  type        = number
  default     = 50
  description = "Optional monthly budget alert amount in USD when enable_budget_alert = true."
}

variable "create_notebook_network" {
  type        = bool
  default     = true
  description = "Provision a $0/month Private Google Access VPC and subnet by default for BigQuery Studio and Colab Enterprise notebooks."
}

variable "vpc_name" {
  type        = string
  default     = "okf-pga-vpc"
  description = "VPC name created when create_notebook_network = true or enable_network_pga = true."
}

variable "subnet_name" {
  type        = string
  default     = "okf-pga-subnet"
  description = "Private Google Access subnet name created when create_notebook_network = true or enable_network_pga = true."
}

variable "subnet_cidr" {
  type        = string
  default     = "10.44.0.0/24"
  description = "Disjoint RFC 1918 private IPv4 CIDR range (/16 to /28) for the Private Google Access notebook subnet."

  validation {
    condition = (
      can(cidrnetmask(var.subnet_cidr)) &&
      can(regex("^(?:10\\.|172\\.(?:1[6-9]|2[0-9]|3[01])\\.|192\\.168\\.)", var.subnet_cidr)) &&
      can(regex("/(?:1[6-9]|2[0-8])$", var.subnet_cidr))
    )
    error_message = "subnet_cidr must be a valid RFC 1918 private IPv4 CIDR (10.0.0.0/8, 172.16.0.0/12, or 192.168.0.0/16) with a prefix length between /16 and /28."
  }
}

variable "labels" {
  type = map(string)
  default = {
    workshop   = "open-knowledge-format"
    managed_by = "terraform"
  }
  description = "Resource labels applied across workshop infrastructure for FinOps attribution."
}

# ------------------------------------------------------------------------------
# Optional Costly or Egress Flags (ALL default = false)
# ------------------------------------------------------------------------------

variable "enable_network_pga" {
  type        = bool
  default     = false
  description = "Opt-in toggle to provision Cloud Router and subnet-scoped Cloud NAT on the Private Google Access VPC for private outbound internet egress without VM external IPs."
}

variable "enable_vpc_flow_logs" {
  type        = bool
  default     = false
  description = "Opt-in toggle to enable VPC Flow Logs on the Private Google Access subnet (off by default to avoid idle log ingestion charges)."
}

variable "enable_budget_alert" {
  type        = bool
  default     = false
  description = "Opt-in toggle to provision a Cloud Billing budget alert (requires billing_account_id)."
}
