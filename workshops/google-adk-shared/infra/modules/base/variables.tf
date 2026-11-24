# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for the ADK workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, GCS, Artifact Registry, and workshop services."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery location for adk_workshop and agent_analytics datasets."
  type        = string
  default     = "US"
}

variable "workshop_slug" {
  description = "Full workshop directory slug (e.g., google-adk-basics)."
  type        = string

  validation {
    condition     = can(regex("^google-adk-[a-z0-9-]+$", var.workshop_slug))
    error_message = "workshop_slug must match ^google-adk-[a-z0-9-]+$."
  }
}

variable "workshop_short_name" {
  description = "Short workshop identifier (basics, intermediate, advanced, agentcli) used in bucket and SA names."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{2,14}$", var.workshop_short_name))
    error_message = "workshop_short_name must be 2-14 lowercase alphanumeric characters."
  }
}

variable "extra_apis" {
  description = "Additional workshop-specific Google Cloud APIs to enable alongside the shared base APIs."
  type        = set(string)
  default     = []
}

variable "artifacts_bucket_name" {
  description = "Optional GCS bucket name override (defaults to <project_id>-adk-<workshop_short_name>)."
  type        = string
  default     = ""
}

variable "bucket_lifecycle_days" {
  description = "Age in days after which temporary workshop GCS objects are automatically deleted."
  type        = number
  default     = 7

  validation {
    condition     = var.bucket_lifecycle_days >= 1 && var.bucket_lifecycle_days <= 365
    error_message = "bucket_lifecycle_days must be between 1 and 365."
  }
}

variable "manage_shared_datasets" {
  description = "When true, create and manage the adk_workshop and agent_analytics BigQuery datasets."
  type        = bool
  default     = true
}

variable "bq_workshop_dataset_id" {
  description = "BigQuery dataset ID for workshop scratch tables and copied TheLook tables."
  type        = string
  default     = "adk_workshop"
}

variable "bq_analytics_dataset_id" {
  description = "BigQuery dataset ID for BigQueryAgentAnalyticsPlugin agent_events tables."
  type        = string
  default     = "agent_analytics"
}

variable "bq_default_table_expiration_ms" {
  description = "Default BigQuery table expiration in milliseconds (default: 7 days = 604800000 ms)."
  type        = number
  default     = 604800000

  validation {
    condition     = var.bq_default_table_expiration_ms >= 3600000
    error_message = "bq_default_table_expiration_ms must be at least 3600000 ms (1 hour)."
  }
}

variable "artifact_registry_repo_id" {
  description = "Optional Artifact Registry repository ID override (defaults to var.workshop_slug)."
  type        = string
  default     = ""
}

variable "runtime_sa_id" {
  description = "Optional keyless runtime service account ID override (defaults to adk-<workshop_short_name>-rt)."
  type        = string
  default     = ""

  validation {
    condition     = var.runtime_sa_id == "" || can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.runtime_sa_id))
    error_message = "runtime_sa_id must be empty or 6-30 lowercase letters, digits, or hyphens starting with a letter."
  }
}

variable "extra_runtime_sa_roles" {
  description = "Additional workshop-specific least-privilege IAM roles granted to the keyless runtime SA."
  type        = set(string)
  default     = []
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
  description = "Cloud Billing account ID (required when enable_budget_alert = true; e.g., 012345-6789AB-CDEF01)."
  type        = string
  default     = ""
}

variable "budget_amount_usd" {
  description = "Monthly budget threshold amount in whole currency units when enable_budget_alert = true."
  type        = number
  default     = 25
}

variable "budget_currency_code" {
  description = "ISO-4217 currency code for the optional billing budget."
  type        = string
  default     = "USD"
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
