# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

variable "staging_project_id" {
  description = "Google Cloud project ID for staging deployments."
  type        = string
}

variable "prod_project_id" {
  description = "Google Cloud project ID for production deployments."
  type        = string
}

variable "cicd_runner_project_id" {
  description = "Google Cloud project ID hosting the WIF pool and CI/CD runner identity."
  type        = string
}

variable "region" {
  description = "Primary regional GCP location."
  type        = string
  default     = "us-central1"
}

variable "project_name" {
  description = "Short DNS-safe agent project name."
  type        = string
  default     = "thelook-analyst"
}

variable "repository_owner" {
  description = "GitHub organization or username allowed to impersonate the CI/CD identity."
  type        = string
}

variable "repository_name" {
  description = "GitHub repository name allowed to impersonate the CI/CD identity."
  type        = string
}
