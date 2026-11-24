# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for the ADK Intermediate workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, DLP, Eventarc, and GCS."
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

variable "pubsub_topic_id" {
  description = "Pub/Sub topic ID for pipeline alert triage events."
  type        = string
  default     = "adk-thelook-pipeline-alerts"
}

variable "pubsub_subscription_id" {
  description = "Pub/Sub subscription ID attached to the pipeline alerts topic."
  type        = string
  default     = "adk-thelook-pipeline-alerts-sub"
}

variable "eventarc_bus_id" {
  description = "Eventarc message bus ID for publishing triage decisions."
  type        = string
  default     = "adk-thelook-triage-bus"
}

variable "dlp_template_id" {
  description = "Sensitive Data Protection (Cloud DLP) de-identify template ID."
  type        = string
  default     = "adk-thelook-pii-deid"
}

variable "enable_knowledge_catalog_aspect" {
  description = "When true, create the Knowledge Catalog sensitivity aspect type for copied TheLook tables."
  type        = bool
  default     = true
}

variable "aspect_type_id" {
  description = "Knowledge Catalog (Dataplex) aspect type ID for table sensitivity classification."
  type        = string
  default     = "adk-data-sensitivity"
}
