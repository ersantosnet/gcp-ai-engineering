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
  description = "Org-Policy-compliant GCS bucket holding synthetic SOPs and metadata job artifacts."
  value       = google_storage_bucket.workshop_assets.name
}

output "bq_dataset_id" {
  description = "Project-owned BigQuery dataset ID (7-day default table TTL)."
  value       = var.bq_dataset_id
}

output "bq_connection_id" {
  description = "BigQuery Cloud Resource connection name for BigLake Object Tables."
  value       = google_bigquery_connection.kc_ai_conn.name
}

output "bq_connection_service_account" {
  description = "Google-managed service account attached to the BigQuery Cloud Resource connection."
  value       = google_bigquery_connection.kc_ai_conn.cloud_resource[0].service_account_id
}

output "metadata_feeds_topic_id" {
  description = "Pub/Sub topic ID for Knowledge Catalog metadataFeeds notifications."
  value       = google_pubsub_topic.metadata_feeds.id
}

output "dlp_deidentify_template_name" {
  description = "Regional Cloud DLP v2 de-identification template resource name."
  value       = var.create_safety_templates ? google_data_loss_prevention_deidentify_template.kc_ai_dlp[0].name : ""
}
