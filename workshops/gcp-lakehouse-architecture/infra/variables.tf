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

# ------------------------------------------------------------------------------
# Core Project & Regional Spine Variables (Writable us-central1)
# ------------------------------------------------------------------------------

variable "project_id" {
  description = "Target Google Cloud project ID for the Google Cloud Lakehouse Architecture workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary regional location for writable GCS HNS storage, Lakehouse Iceberg REST catalog metadata, Cloud DLP v2, Regional Model Armor, and opt-in modules."
  type        = string
  default     = "us-central1"

  validation {
    condition     = var.region != "" && lower(var.region) != "global"
    error_message = "region must be a concrete Google Cloud region (for example, us-central1), never 'global'."
  }
}

variable "bq_location" {
  description = "BigQuery location for writable workshop datasets and Cloud Resource connection (co-located in us-central1; read-only public datasets stay in US)."
  type        = string
  default     = "us-central1"
}

variable "bq_dataset_id" {
  description = "Primary BigQuery dataset ID for shared workshop tables, views, and routines."
  type        = string
  default     = "lakehouse_workshop"
}

variable "bq_medallion_datasets" {
  description = "Co-located Medallion BigQuery dataset IDs provisioned alongside the primary workshop dataset."
  type        = map(string)
  default = {
    bronze = "lakehouse_bronze"
    silver = "lakehouse_silver"
    gold   = "lakehouse_gold"
  }
}

variable "bq_storage_billing_model" {
  description = "BigQuery dataset storage billing model (LOGICAL or PHYSICAL). Default LOGICAL avoids high-churn Time Travel spikes."
  type        = string
  default     = "LOGICAL"

  validation {
    condition     = contains(["LOGICAL", "PHYSICAL"], var.bq_storage_billing_model)
    error_message = "bq_storage_billing_model must be LOGICAL or PHYSICAL."
  }
}

variable "bq_connection_id" {
  description = "BigQuery Cloud Resource connection ID used by Lakehouse Object Tables, remote Gemini models, and cross-engine labs."
  type        = string
  default     = "lakehouse_conn"
}

variable "lakehouse_bucket_name" {
  description = "Optional override for the writable UBLA GCS lakehouse warehouse bucket (defaults to <project_id>-lakehouse-ws)."
  type        = string
  default     = ""
}

variable "enable_catalog_bucket_hns" {
  description = "Enable Hierarchical Namespace (HNS) on the Iceberg REST catalog warehouse bucket (false by default because BigLake vended-credentials tokens scope to storage.objectUser without storage.folders.create for BigQuery CREATE TABLE P.C.N.T; a dedicated companion HNS bucket is always provisioned for Spark/AI staging)."
  type        = bool
  default     = false
}

variable "managed_folder_prefixes" {
  description = "GCS Managed Folder paths created inside the lakehouse bucket (each must end with a trailing '/')."
  type        = set(string)
  default     = ["bronze/", "silver/", "gold/"]

  validation {
    condition     = alltrue([for p in var.managed_folder_prefixes : endswith(p, "/")])
    error_message = "Every entry in managed_folder_prefixes must end with a trailing '/'."
  }
}

variable "force_destroy_bucket" {
  description = "Allow Terraform destroy to delete non-empty ephemeral workshop GCS buckets."
  type        = bool
  default     = true
}

variable "bucket_soft_delete_seconds" {
  description = "GCS bucket soft-delete retention duration in seconds (default 604800 = 7 days; set 0 to disable)."
  type        = number
  default     = 604800

  validation {
    condition     = var.bucket_soft_delete_seconds == 0 || (var.bucket_soft_delete_seconds >= 604800 && var.bucket_soft_delete_seconds <= 7776000)
    error_message = "bucket_soft_delete_seconds must be 0 or between 604800 (7 days) and 7776000 (90 days)."
  }
}

variable "bucket_retention_period_seconds" {
  description = "Optional unlocked GCS bucket retention policy duration in seconds (0 disables retention policy so ephemeral teardown succeeds)."
  type        = number
  default     = 0

  validation {
    condition     = var.bucket_retention_period_seconds >= 0
    error_message = "bucket_retention_period_seconds must be non-negative."
  }
}

variable "manage_shared_datasets" {
  description = "When true, Terraform manages the lakehouse_workshop and Medallion BigQuery datasets."
  type        = bool
  default     = true
}

# ------------------------------------------------------------------------------
# Lakehouse Iceberg REST Runtime Catalog Variables
# ------------------------------------------------------------------------------

variable "manage_biglake_catalog" {
  description = "When true, Terraform provisions the google_biglake_iceberg_catalog and default namespace."
  type        = bool
  default     = true
}

variable "lakehouse_catalog_id" {
  description = "Lakehouse Iceberg REST catalog name when lakehouse_catalog_type is CATALOG_TYPE_BIGLAKE (CATALOG_TYPE_GCS_BUCKET always uses the exact bucket name)."
  type        = string
  default     = "lakehouse_catalog"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_-]{2,62}$", var.lakehouse_catalog_id))
    error_message = "lakehouse_catalog_id must be 3-63 lowercase letters, digits, underscores, or hyphens, starting with a letter."
  }
}

variable "lakehouse_catalog_type" {
  description = "IcebergCatalog type: CATALOG_TYPE_BIGLAKE (named catalog with default_location) or CATALOG_TYPE_GCS_BUCKET (name matches bucket)."
  type        = string
  default     = "CATALOG_TYPE_BIGLAKE"

  validation {
    condition     = contains(["CATALOG_TYPE_BIGLAKE", "CATALOG_TYPE_GCS_BUCKET"], var.lakehouse_catalog_type)
    error_message = "lakehouse_catalog_type must be CATALOG_TYPE_BIGLAKE or CATALOG_TYPE_GCS_BUCKET."
  }
}

variable "lakehouse_credential_mode" {
  description = "Credential mode for the Lakehouse Iceberg REST catalog (CREDENTIAL_MODE_VENDED_CREDENTIALS or CREDENTIAL_MODE_END_USER)."
  type        = string
  default     = "CREDENTIAL_MODE_VENDED_CREDENTIALS"

  validation {
    condition     = contains(["CREDENTIAL_MODE_VENDED_CREDENTIALS", "CREDENTIAL_MODE_END_USER"], var.lakehouse_credential_mode)
    error_message = "lakehouse_credential_mode must be CREDENTIAL_MODE_VENDED_CREDENTIALS or CREDENTIAL_MODE_END_USER."
  }
}

variable "iceberg_namespace" {
  description = "Default Iceberg REST namespace created inside the Lakehouse runtime catalog."
  type        = string
  default     = "medallion"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{1,62}$", var.iceberg_namespace))
    error_message = "iceberg_namespace must be 2-63 lowercase letters, digits, or underscores, starting with a letter."
  }
}

# ------------------------------------------------------------------------------
# Regional Safety Gate Templates (DLP v2 in TF; Regional Model Armor via Python)
# ------------------------------------------------------------------------------

variable "create_safety_templates" {
  description = "When true, Terraform provisions the regional Cloud DLP v2 de-identification template."
  type        = bool
  default     = true
}

variable "dlp_deidentify_template_id" {
  description = "Hyphenated AIP-122 ID for the regional Cloud DLP v2 de-identification template."
  type        = string
  default     = "lakehouse-workshop-dlp-deid"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,62}$", var.dlp_deidentify_template_id))
    error_message = "dlp_deidentify_template_id must be a lowercase hyphenated AIP-122 identifier."
  }
}

variable "model_armor_template_id" {
  description = "Hyphenated AIP-122 ID for the Regional Model Armor template (provisioned in bootstrap_lakehouse.py and tracked in lakehouse_lab.ledger; floor settings are never modified)."
  type        = string
  default     = "lakehouse-workshop-ma-guard"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,62}$", var.model_armor_template_id))
    error_message = "model_armor_template_id must be a lowercase hyphenated AIP-122 identifier."
  }
}

# ------------------------------------------------------------------------------
# Optional Knowledge Catalog Core & Developer Principal IAM
# ------------------------------------------------------------------------------

variable "create_knowledge_catalog_core" {
  description = "When true, Terraform also manages the regional Knowledge Catalog entry group and medallion aspect type (otherwise managed on demand by bootstrap_lakehouse.py and ledger)."
  type        = bool
  default     = false
}

variable "active_principal_member" {
  description = "Optional IAM principal (for example, user:architect@example.com) granted workshop developer roles."
  type        = string
  default     = ""
}

variable "labels" {
  description = "Resource labels applied to workshop storage, BigQuery datasets, and opt-in module resources."
  type        = map(string)
  default = {
    workshop   = "gcp-lakehouse-architecture"
    managed_by = "terraform"
  }
}

# ------------------------------------------------------------------------------
# Four Default-Off Opt-In Feature Flags (Zero Idle Cost by Default)
# ------------------------------------------------------------------------------

variable "enable_spark_network" {
  description = "Opt-in custom VPC, Private Google Access subnet, internal shuffle firewall, Cloud Router, Cloud NAT, and optional Secure Web Proxy subnet for Managed Spark labs (Module 05)."
  type        = bool
  default     = false
}

variable "spark_vpc_name" {
  description = "Custom VPC network name used when enable_spark_network = true."
  type        = string
  default     = "lakehouse-spark-vpc"
}

variable "spark_subnet_name" {
  description = "Private Google Access subnet name used when enable_spark_network = true."
  type        = string
  default     = "lakehouse-spark-us-central1"
}

variable "spark_subnet_cidr" {
  description = "IPv4 CIDR block for the opt-in Private Google Access Managed Spark subnet."
  type        = string
  default     = "10.30.0.0/20"
}

variable "enable_secure_web_proxy" {
  description = "When true alongside enable_spark_network, allocates the regional managed proxy-only subnet for Secure Web Proxy egress."
  type        = bool
  default     = false
}

variable "enable_org_hierarchy" {
  description = "Opt-in Folder/Project compute-storage split, Custom Org Policy constraint templates (analyticshub, dataplex, lineage), PAM JIT entitlement, and VPC-SC Dry-Run perimeter (Module 02)."
  type        = bool
  default     = false
}

variable "organization_id" {
  description = "Optional numeric Google Cloud Organization ID required for org-scoped resources inside modules/org_hierarchy."
  type        = string
  default     = ""
}

variable "billing_account_id" {
  description = "Optional Google Cloud Billing Account ID used only when creating split compute/storage projects inside modules/org_hierarchy."
  type        = string
  default     = ""
}

variable "project_number" {
  description = "Optional project number string used when attaching the target project to the opt-in VPC-SC Dry-Run service perimeter."
  type        = string
  default     = ""
}

variable "org_hierarchy_create_folders" {
  description = "Create Lakehouse root, platform-storage, and domain-compute folders when enable_org_hierarchy = true and organization_id is set."
  type        = bool
  default     = false
}

variable "org_hierarchy_create_custom_constraints" {
  description = "Create custom Org Policy constraints for Analytics Hub, Knowledge Catalog (Dataplex), and Data Lineage when enable_org_hierarchy = true and organization_id is set."
  type        = bool
  default     = false
}

variable "org_hierarchy_create_pam_entitlement" {
  description = "Create a project-scoped PAM JIT entitlement for temporary Lakehouse admin elevation when enable_org_hierarchy = true."
  type        = bool
  default     = false
}

variable "pam_eligible_principals" {
  description = "IAM principals eligible to request temporary PAM JIT elevation (for example, ['user:architect@example.com'])."
  type        = list(string)
  default     = []
}

variable "pam_approver_principals" {
  description = "Optional IAM principals required to manually approve PAM JIT grants."
  type        = list(string)
  default     = []
}

variable "org_hierarchy_create_vpc_sc_dry_run" {
  description = "Create a VPC-SC Dry-Run access policy and service perimeter when enable_org_hierarchy = true and organization_id/project_number are set."
  type        = bool
  default     = false
}

variable "enable_composer3" {
  description = "Opt-in Cloud Composer 3 (Managed Service for Apache Airflow) environment for Module 06 orchestration labs."
  type        = bool
  default     = false
}

variable "composer3_environment_name" {
  description = "Cloud Composer 3 environment name used when enable_composer3 = true."
  type        = string
  default     = "lakehouse-composer3"
}

variable "composer3_image_version" {
  description = "Cloud Composer 3 software image version (supports Airflow 2.11 default or Airflow 3.x images such as composer-3-airflow-3)."
  type        = string
  default     = "composer-3-airflow-2.11.1"
}

variable "composer3_enable_private_environment" {
  description = "Enable Private IP isolation on the opt-in Cloud Composer 3 environment."
  type        = bool
  default     = true
}

variable "enable_cross_cloud_federation" {
  description = "Opt-in regional Secret Manager secret, keyless Workload Identity Federation pool/providers, and optional federated Iceberg catalog skeleton for Module 07 Borderless Lakehouse labs."
  type        = bool
  default     = false
}

variable "federation_oidc_issuer_uri" {
  description = "Optional external OIDC issuer URL (for Databricks, Snowflake, SAP BDC, or Entra ID) used when enable_cross_cloud_federation = true."
  type        = string
  default     = ""
}

variable "federation_aws_account_id" {
  description = "Optional 12-digit AWS account ID for keyless AWS Glue/S3 Workload Identity Federation when enable_cross_cloud_federation = true."
  type        = string
  default     = ""
}
