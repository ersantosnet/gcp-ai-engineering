# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "project_id" {
  description = "Target Google Cloud project ID for TheLook Analyst Stage 4."
  type        = string
}

variable "region" {
  description = "Primary regional GCP location for Agent Runtime, Cloud Run, and storage."
  type        = string
  default     = "us-central1"
}

variable "project_name" {
  description = "Short DNS-safe agent project name."
  type        = string
  default     = "thelook-analyst"
}

variable "force_destroy_storage" {
  description = "Allow Terraform destroy to delete ephemeral lab bucket contents."
  type        = bool
  default     = true
}
