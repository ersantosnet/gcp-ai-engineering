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

output "environment_id" {
  description = "Full resource ID of the Cloud Composer 3 environment."
  value       = google_composer_environment.lakehouse.id
}

output "environment_name" {
  description = "Short name of the Cloud Composer 3 environment."
  value       = google_composer_environment.lakehouse.name
}

output "worker_service_account_email" {
  description = "Dedicated least-privilege service account email attached to Composer 3 workers."
  value       = google_service_account.composer_worker.email
}

output "remote_mcp_endpoint" {
  description = "Regional Managed Service for Apache Airflow Remote MCP endpoint URL."
  value       = "https://composer.${var.region}.rep.googleapis.com/mcp"
}
