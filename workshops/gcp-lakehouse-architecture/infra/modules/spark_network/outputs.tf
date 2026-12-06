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

output "vpc_network_id" {
  description = "Resource ID of the custom Managed Spark VPC network."
  value       = google_compute_network.spark_vpc.id
}

output "vpc_network_name" {
  description = "Name of the custom Managed Spark VPC network."
  value       = google_compute_network.spark_vpc.name
}

output "subnetwork_id" {
  description = "Resource ID of the Private Google Access Managed Spark subnetwork."
  value       = google_compute_subnetwork.spark_subnet.id
}

output "subnetwork_uri" {
  description = "Relative resource URI of the Private Google Access subnetwork."
  value       = "projects/${var.project_id}/regions/${var.region}/subnetworks/${google_compute_subnetwork.spark_subnet.name}"
}

output "router_name" {
  description = "Regional Cloud Router name."
  value       = google_compute_router.spark_router.name
}

output "nat_name" {
  description = "Regional Cloud NAT gateway name."
  value       = google_compute_router_nat.spark_nat.name
}

output "swp_proxy_subnet_id" {
  description = "Optional regional managed proxy-only subnet ID for Secure Web Proxy (empty when disabled)."
  value       = var.enable_secure_web_proxy ? google_compute_subnetwork.swp_proxy_only[0].id : ""
}

output "secure_web_proxy_gateway_name" {
  description = "Configured Secure Web Proxy gateway identifier."
  value       = var.secure_web_proxy_gateway_name
}
