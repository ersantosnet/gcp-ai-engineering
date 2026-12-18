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

output "workshop_bucket_name" {
  description = "Org-Policy-compliant GCS bucket holding staged OKF bundles and metadata job artifacts."
  value       = google_storage_bucket.workshop_assets.name
}

output "bq_dataset_id" {
  description = "Project-owned BigQuery dataset ID (7-day default table TTL)."
  value       = var.bq_dataset_id
}

output "entry_group_name" {
  description = "Knowledge Catalog GA Path A EntryGroup resource name."
  value       = google_dataplex_entry_group.okf_retail.name
}

output "entry_type_name" {
  description = "Knowledge Catalog GA Path A custom OKF v0.3 EntryType resource name."
  value       = google_dataplex_entry_type.okf_concept.name
}

output "aspect_type_name" {
  description = "Knowledge Catalog GA Path A custom OKF v0.3 AspectType resource name."
  value       = google_dataplex_aspect_type.okf_concept.name
}

output "metadata_feeds_topic_id" {
  description = "Pub/Sub topic ID for Knowledge Catalog metadataFeeds notifications."
  value       = google_pubsub_topic.metadata_feeds.id
}

output "dlp_deidentify_template_name" {
  description = "Regional Cloud DLP v2 de-identification template resource name."
  value       = var.create_safety_templates ? google_data_loss_prevention_deidentify_template.okf_dlp[0].name : ""
}

output "notebook_vpc_name" {
  description = "Private Google Access VPC name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled)."
  value       = length(google_compute_network.pga_vpc) > 0 ? google_compute_network.pga_vpc[0].name : ""
}

output "notebook_subnet_name" {
  description = "Private Google Access subnet name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled)."
  value       = length(google_compute_subnetwork.pga_subnet) > 0 ? google_compute_subnetwork.pga_subnet[0].name : ""
}

output "notebook_subnet_id" {
  description = "Resource ID of the Private Google Access notebook subnet (empty when networking is disabled)."
  value       = length(google_compute_subnetwork.pga_subnet) > 0 ? google_compute_subnetwork.pga_subnet[0].id : ""
}

output "cloud_nat_enabled" {
  description = "Whether opt-in Cloud Router and subnet-scoped Cloud NAT are provisioned on the notebook subnet."
  value       = length(google_compute_router_nat.pga_nat) > 0
}
