# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for the ADK Basics workshop."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be 6-30 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "Primary Google Cloud region for Vertex AI, Firestore, GCS, and Artifact Registry."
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

variable "enable_firestore" {
  description = "When true, provision a named Firestore Native database for ADK session persistence."
  type        = bool
  default     = true
}

variable "firestore_database_id" {
  description = "Firestore Native database ID for ADK Basics sessions."
  type        = string
  default     = "adk-basics-sessions"
}

variable "enable_vertex_ai_search" {
  description = "Optional: provision a Discovery Engine data store for TheLook policy documents (disabled by default)."
  type        = bool
  default     = false
}

variable "search_location" {
  description = "Location for the optional Vertex AI Search data store."
  type        = string
  default     = "global"
}

variable "search_data_store_id" {
  description = "Data store ID for the optional Vertex AI Search store."
  type        = string
  default     = "thelook-policies-ds"
}

variable "enable_cloud_sql" {
  description = "Optional: provision a small Cloud SQL Postgres 16 instance for DatabaseSessionService (disabled by default)."
  type        = bool
  default     = false
}

variable "cloud_sql_instance_name" {
  description = "Instance name for the optional Cloud SQL Postgres 16 database."
  type        = string
  default     = "adk-basics-sessions"
}

variable "cloud_sql_tier" {
  description = "Machine tier for the optional Cloud SQL Postgres 16 instance."
  type        = string
  default     = "db-f1-micro"
}
