# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for the ADK Advanced workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, Model Armor, Secret Manager, and GCS."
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
  description = "Allow terraform destroy to delete non-empty workshop buckets, BigQuery datasets, and optional Spanner instances."
  type        = bool
  default     = true
}

variable "labels" {
  description = "Additional resource labels merged onto standard workshop = google-adk labels."
  type        = map(string)
  default     = {}
}

variable "placeholder_secret_id" {
  description = "Secret Manager secret ID storing a non-sensitive demo placeholder token."
  type        = string
  default     = "adk-thelook-demo-secret"
}

variable "ambient_pubsub_topic_id" {
  description = "Pub/Sub topic ID for ambient agent trigger events."
  type        = string
  default     = "adk-thelook-ambient-events"
}

variable "ambient_pubsub_subscription_id" {
  description = "Pub/Sub subscription ID attached to the ambient events topic."
  type        = string
  default     = "adk-thelook-ambient-events-sub"
}

variable "enable_spanner" {
  description = "Optional: provision a Spanner instance and database for l04_5_spanner_operational_data_and_vector_search (disabled by default)."
  type        = bool
  default     = false
}

variable "spanner_use_free_trial" {
  description = "When enable_spanner = true, default to a FREE_INSTANCE trial instead of PROVISIONED processing units."
  type        = bool
  default     = true
}

variable "spanner_instance_id" {
  description = "Optional Spanner instance ID."
  type        = string
  default     = "adk-thelook-ops"
}

variable "spanner_database_id" {
  description = "Optional Spanner database ID."
  type        = string
  default     = "thelook_orders"
}

variable "eventarc_bus_id" {
  description = "Eventarc message bus ID for ambient agent CloudEvents."
  type        = string
  default     = "adk-thelook-ambient-bus"
}

variable "dlp_inspect_template_id" {
  description = "Cloud DLP inspect template ID for TheLook PII inspection."
  type        = string
  default     = "adk-thelook-pii-inspect"
}

variable "dlp_deidentify_template_id" {
  description = "Cloud DLP de-identify template ID used before Regional Model Armor screening."
  type        = string
  default     = "adk-advanced-pii-deid"
}
