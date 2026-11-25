# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.12.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = ">= 6.12.0"
    }
  }
}

provider "google" {
  project               = var.cicd_runner_project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.cicd_runner_project_id
}

provider "google-beta" {
  project               = var.cicd_runner_project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.cicd_runner_project_id
}
