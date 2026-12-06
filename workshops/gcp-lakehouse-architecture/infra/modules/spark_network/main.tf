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

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 8.0.0"
    }
  }
}

locals {
  spark_network_apis = setunion(
    toset([
      "compute.googleapis.com",
      "dataproc.googleapis.com",
    ]),
    var.enable_secure_web_proxy ? toset([
      "networkservices.googleapis.com",
      "networksecurity.googleapis.com",
    ]) : toset([])
  )
}

resource "google_project_service" "spark_apis" {
  for_each                   = local.spark_network_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

resource "google_compute_network" "spark_vpc" {
  project                 = var.project_id
  name                    = var.vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Opt-in Private Google Access VPC for Managed Service for Apache Spark workloads (skipDefaultNetworkCreation compatible)."

  depends_on = [
    google_project_service.spark_apis["compute.googleapis.com"],
  ]
}

resource "google_compute_subnetwork" "spark_subnet" {
  project                  = var.project_id
  name                     = var.subnet_name
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.spark_vpc.id
  private_ip_google_access = true
  stack_type               = "IPV4_ONLY"
  description              = "Private Google Access subnet for private Managed Spark sessions and batches (no external VM IPs)."
}

resource "google_compute_subnetwork" "swp_proxy_only" {
  count         = var.enable_secure_web_proxy ? 1 : 0
  project       = var.project_id
  name          = "${var.vpc_name}-swp-proxy-${var.region}"
  ip_cidr_range = var.swp_proxy_only_subnet_cidr
  region        = var.region
  network       = google_compute_network.spark_vpc.id
  purpose       = "REGIONAL_MANAGED_PROXY"
  role          = "ACTIVE"
  description   = "Optional regional proxy-only subnetwork reserved for Secure Web Proxy (${var.secure_web_proxy_gateway_name})."
}

resource "google_compute_firewall" "spark_internal_shuffle" {
  project       = var.project_id
  name          = "${var.vpc_name}-allow-internal-shuffle"
  network       = google_compute_network.spark_vpc.name
  direction     = "INGRESS"
  priority      = 1000
  description   = "Allow intra-subnet TCP, UDP, and ICMP traffic for Managed Spark shuffle communication."
  source_ranges = [var.subnet_cidr]

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "icmp"
  }
}

resource "google_compute_router" "spark_router" {
  project     = var.project_id
  name        = "${var.vpc_name}-router-${var.region}"
  region      = var.region
  network     = google_compute_network.spark_vpc.id
  description = "Regional Cloud Router backing Cloud NAT for private Managed Spark workers."
}

resource "google_compute_router_nat" "spark_nat" {
  project                            = var.project_id
  name                               = "${var.vpc_name}-nat-${var.region}"
  router                             = google_compute_router.spark_router.name
  region                             = google_compute_router.spark_router.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}
