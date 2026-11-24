# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for the ADK Agents CLI workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, Cloud Run, Cloud Build, and Artifact Registry."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery location for adk_workshop and agent_analytics datasets."
  type        = string
  default     = "US"
}

variable "manage_shared_datasets" {
  description = "When true, create and manage the adk_workshop and agent_analytics BigQuery datasets."
  type        = bool
  default     = true
}

variable "active_principal_member" {
  description = "Optional IAM member (e.g., user:learner@example.com) granted roles/mcp.toolUser."
  type        = string
  default     = ""
}

variable "enable_budget_alert" {
  description = "When true, provision a Cloud Billing budget alert scoped to this project."
  type        = bool
  default     = false
}

variable "billing_account" {
  description = "Cloud Billing account ID (required when enable_budget_alert = true)."
  type        = string
  default     = ""
}

variable "budget_amount_usd" {
  description = "Monthly budget threshold amount in whole USD units when enable_budget_alert = true."
  type        = number
  default     = 25
}

variable "force_destroy_storage" {
  description = "Allow terraform destroy to delete non-empty workshop buckets and BigQuery datasets."
  type        = bool
  default     = true
}

variable "labels" {
  description = "Additional resource labels merged onto standard workshop = google-adk labels."
  type        = map(string)
  default     = {}
}

variable "enable_wif_cicd" {
  description = "Optional: provision keyless Workload Identity Federation pool and GitHub OIDC provider (disabled by default)."
  type        = bool
  default     = false
}

variable "wif_pool_id" {
  description = "Workload Identity Pool ID for CI/CD federation."
  type        = string
  default     = "adk-agentcli-cicd-pool"
}

variable "wif_provider_id" {
  description = "Workload Identity Pool Provider ID for GitHub OIDC."
  type        = string
  default     = "github-oidc"
}

variable "github_repository" {
  description = "GitHub repository slug (owner/repo) allowed to impersonate the runtime SA via WIF."
  type        = string
  default     = "owner/repo"
}

variable "enable_gke_autopilot" {
  description = "Optional: provision an Org-Policy-compliant GKE Autopilot cluster and VPC (disabled by default; validated offline)."
  type        = bool
  default     = false
}

variable "gke_cluster_name" {
  description = "Optional GKE Autopilot cluster name."
  type        = string
  default     = "adk-agentcli-autopilot"
}

variable "gke_vpc_name" {
  description = "Optional custom VPC network name for GKE Autopilot."
  type        = string
  default     = "adk-agentcli-vpc"
}

variable "gke_subnet_cidr" {
  description = "Primary CIDR range for the optional GKE Autopilot subnetwork."
  type        = string
  default     = "10.40.0.0/20"
}

variable "gke_pods_cidr" {
  description = "Secondary CIDR range for GKE Autopilot pods."
  type        = string
  default     = "10.41.0.0/16"
}

variable "gke_services_cidr" {
  description = "Secondary CIDR range for GKE Autopilot services."
  type        = string
  default     = "10.42.0.0/20"
}
