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

output "regional_secret_name" {
  description = "Full resource name of the regional Secret Manager secret co-located in var.region."
  value       = google_secret_manager_regional_secret.federation_credentials.name
}

output "workload_identity_pool_name" {
  description = "Full resource name of the Borderless Lakehouse Workload Identity Pool."
  value       = google_iam_workload_identity_pool.borderless.name
}

output "oidc_provider_name" {
  description = "Full resource name of the optional OIDC Workload Identity Pool provider (empty when disabled)."
  value       = var.oidc_issuer_uri != "" ? google_iam_workload_identity_pool_provider.oidc[0].name : ""
}

output "aws_provider_name" {
  description = "Full resource name of the optional AWS Workload Identity Pool provider (empty when disabled)."
  value       = var.aws_account_id != "" ? google_iam_workload_identity_pool_provider.aws[0].name : ""
}

output "federation_service_account_email" {
  description = "Dedicated keyless federation reader service account email."
  value       = google_service_account.federation_reader.email
}

output "federated_catalog_name" {
  description = "Optional federated Lakehouse Iceberg REST catalog name (empty when disabled)."
  value       = var.enable_federated_catalog && (local.use_unity || local.use_glue) ? google_biglake_iceberg_catalog.federated[0].name : ""
}
