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
  description = "Primary workshop project ID used for project-scoped PAM entitlements and label defaults."
  type        = string
}

variable "project_number" {
  description = "Numeric project number string attached to the optional VPC-SC Dry-Run perimeter (never hardcode real project numbers)."
  type        = string
  default     = ""
}

variable "organization_id" {
  description = "Numeric Google Cloud Organization ID (without 'organizations/' prefix) required for folders, custom Org Policy constraints, and VPC-SC access policies."
  type        = string
  default     = ""
}

variable "billing_account_id" {
  description = "Optional Billing Account ID used only when create_compute_storage_projects = true."
  type        = string
  default     = ""
}

variable "folder_display_prefix" {
  description = "Display-name prefix for optional Lakehouse resource hierarchy folders."
  type        = string
  default     = "lakehouse-ws"
}

variable "create_folders" {
  description = "Create Lakehouse root, platform-storage, and domain-compute folders under organization_id."
  type        = bool
  default     = false
}

variable "create_compute_storage_projects" {
  description = "Create separate storage-host and compute-domain projects inside the Lakehouse folders (requires create_folders = true and billing_account_id)."
  type        = bool
  default     = false
}

variable "storage_project_id" {
  description = "Globally unique project ID for the split storage-host project (required when create_compute_storage_projects = true)."
  type        = string
  default     = ""
}

variable "compute_project_id" {
  description = "Globally unique project ID for the split domain-compute project (required when create_compute_storage_projects = true)."
  type        = string
  default     = ""
}

variable "create_custom_constraints" {
  description = "Create custom Organization Policy constraints for Analytics Hub, Knowledge Catalog (Dataplex), and Data Lineage."
  type        = bool
  default     = false
}

variable "create_pam_entitlement" {
  description = "Create a Privileged Access Manager (PAM) JIT entitlement for temporary Lakehouse admin access."
  type        = bool
  default     = false
}

variable "pam_entitlement_id" {
  description = "AIP-122 ID for the PAM JIT entitlement."
  type        = string
  default     = "lakehouse-jit-biglake-admin"
}

variable "pam_max_request_duration" {
  description = "Maximum JIT elevation grant duration in seconds (for example, 3600s)."
  type        = string
  default     = "3600s"
}

variable "pam_eligible_principals" {
  description = "IAM v1 principals eligible to request the PAM JIT grant."
  type        = list(string)
  default     = []
}

variable "pam_approver_principals" {
  description = "Optional IAM v1 principals for manual approval of PAM JIT grants."
  type        = list(string)
  default     = []
}

variable "create_vpc_sc_dry_run" {
  description = "Create a VPC Service Controls Dry-Run service perimeter protecting Lakehouse APIs."
  type        = bool
  default     = false
}

variable "existing_access_policy_name" {
  description = "Optional existing Access Context Manager policy ID (for example, 'accessPolicies/POLICY_ID'); if empty, creates a new policy under organization_id."
  type        = string
  default     = ""
}

variable "labels" {
  description = "Labels applied to optional projects created by this module."
  type        = map(string)
  default     = {}
}
