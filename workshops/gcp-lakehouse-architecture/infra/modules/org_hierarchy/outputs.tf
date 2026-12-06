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

output "folder_names" {
  description = "Created Lakehouse resource hierarchy folder names (empty map when create_folders = false)."
  value = local.manage_folders ? {
    root             = google_folder.lakehouse_root[0].name
    platform_storage = google_folder.platform_storage[0].name
    domain_compute   = google_folder.domain_compute[0].name
  } : {}
}

output "split_project_ids" {
  description = "Created storage-host and domain-compute project IDs (empty map when disabled)."
  value = local.manage_split_projects ? {
    storage_host   = google_project.storage_host[0].project_id
    compute_domain = google_project.compute_domain[0].project_id
  } : {}
}

output "custom_constraint_names" {
  description = "Created custom Organization Policy constraint resource names."
  value = local.manage_constraints ? [
    google_org_policy_custom_constraint.analyticshub_require_description[0].name,
    google_org_policy_custom_constraint.dataplex_require_aspect_description[0].name,
    google_org_policy_custom_constraint.lineage_require_process_display_name[0].name,
  ] : []
}

output "pam_entitlement_name" {
  description = "Created PAM JIT entitlement full name (empty when disabled)."
  value       = local.manage_pam ? google_privileged_access_manager_entitlement.lakehouse_jit_admin[0].name : ""
}

output "vpc_sc_dry_run_perimeter_name" {
  description = "Created VPC-SC Dry-Run service perimeter name (empty when disabled)."
  value       = local.manage_dry_run ? google_access_context_manager_service_perimeter.lakehouse_dry_run[0].name : ""
}
