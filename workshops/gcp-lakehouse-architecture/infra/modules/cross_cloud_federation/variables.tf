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
  description = "Region for the regional Secret Manager secret and optional federated catalog primary_location (must co-locate to avoid Break-It 07.1 location mismatch)."
  type        = string
  default     = "us-central1"
}

variable "regional_secret_id" {
  description = "Regional Secret Manager secret ID holding external catalog OAuth/token metadata (no secret version payload is stored in Terraform state)."
  type        = string
  default     = "lakehouse-borderless-catalog-cred"
}

variable "workload_identity_pool_id" {
  description = "Workload Identity Pool ID (4-32 lowercase letters, digits, or hyphens) for keyless cross-cloud federation and SAP BDC zero-copy publish."
  type        = string
  default     = "lakehouse-borderless-wif"
}

variable "oidc_issuer_uri" {
  description = "Optional external OIDC issuer URL (for example, SAP BDC, Databricks, Snowflake, or Entra ID); leave empty to skip creating the OIDC provider."
  type        = string
  default     = ""
}

variable "oidc_allowed_audiences" {
  description = "Optional allowed audience ('aud') claims accepted by the OIDC Workload Identity Pool provider."
  type        = list(string)
  default     = []
}

variable "oidc_attribute_condition" {
  description = "Optional CEL attribute condition restricting which external OIDC tokens can exchange credentials."
  type        = string
  default     = "assertion.sub != ''"
}

variable "aws_account_id" {
  description = "Optional 12-digit AWS account ID for keyless AWS Glue/S3 Workload Identity Federation; leave empty to skip creating the AWS provider."
  type        = string
  default     = ""
}

variable "federation_service_account_id" {
  description = "Account ID for the keyless federation reader service account impersonated via Workload Identity Federation."
  type        = string
  default     = "lakehouse-federation-sa"
}

variable "lakehouse_bucket_id" {
  description = "Optional writable lakehouse GCS bucket name for scoping SAP BDC zero-copy publish read permissions."
  type        = string
  default     = ""
}

variable "enable_federated_catalog" {
  description = "When true, creates a google_biglake_iceberg_catalog with catalog_type = CATALOG_TYPE_FEDERATED using either Unity Catalog or AWS Glue options."
  type        = bool
  default     = false
}

variable "federated_catalog_name" {
  description = "Name of the optional federated Iceberg REST catalog."
  type        = string
  default     = "lakehouse_federated_catalog"
}

variable "unity_instance_name" {
  description = "Optional Databricks workspace instance name when enable_federated_catalog = true."
  type        = string
  default     = ""
}

variable "unity_catalog_name" {
  description = "Optional Databricks Unity Catalog name when enable_federated_catalog = true."
  type        = string
  default     = ""
}

variable "glue_aws_region" {
  description = "Optional AWS region for AWS Glue catalog federation when enable_federated_catalog = true."
  type        = string
  default     = ""
}

variable "glue_aws_role_arn" {
  description = "Optional AWS IAM role ARN for AWS Glue catalog federation when enable_federated_catalog = true."
  type        = string
  default     = ""
}

variable "glue_warehouse" {
  description = "Optional AWS Glue warehouse identifier (account ID or S3 table bucket) when enable_federated_catalog = true."
  type        = string
  default     = ""
}

variable "labels" {
  description = "Resource labels applied to regional secrets and federation resources."
  type        = map(string)
  default     = {}
}
