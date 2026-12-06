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
  description = "Region for the Managed Spark subnet, Cloud Router, Cloud NAT, and optional Secure Web Proxy subnet."
  type        = string
  default     = "us-central1"
}

variable "vpc_name" {
  description = "Custom-mode VPC network name."
  type        = string
  default     = "lakehouse-spark-vpc"
}

variable "subnet_name" {
  description = "Private Google Access subnetwork name."
  type        = string
  default     = "lakehouse-spark-us-central1"
}

variable "subnet_cidr" {
  description = "IPv4 CIDR block for the Private Google Access subnetwork."
  type        = string
  default     = "10.30.0.0/20"
}

variable "enable_secure_web_proxy" {
  description = "When true, enables networkservices.googleapis.com and creates the regional managed proxy-only subnet for Secure Web Proxy."
  type        = bool
  default     = false
}

variable "secure_web_proxy_gateway_name" {
  description = "Planned Secure Web Proxy gateway identifier used by private egress policy stubs (Lesson 02.1)."
  type        = string
  default     = "lakehouse-swp-gateway"
}

variable "swp_proxy_only_subnet_cidr" {
  description = "IPv4 CIDR block (/23 or larger) for the optional regional managed proxy-only subnet."
  type        = string
  default     = "10.30.16.0/23"
}

variable "labels" {
  description = "Labels propagated to resources that support labeling."
  type        = map(string)
  default     = {}
}
