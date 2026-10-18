# ============================================================================
# StrideAI — Declarative Terraform IaC for GCP Always Free Tier Deployment
# ============================================================================
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.30.0"
    }
  }
}

variable "project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "region" {
  description = "GCP Free-Tier eligible region (us-central1)"
  type        = string
  default     = "us-central1"
}

variable "container_image" {
  description = "Container image URI for StrideAI"
  type        = string
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Least-Privilege Runtime Service Account
resource "google_service_account" "stride_runtime_sa" {
  account_id   = "sa-stride-coach-runtime"
  display_name = "StrideAI Cloud Run Scale-to-Zero Runtime SA"
}

resource "google_project_iam_member" "firestore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.stride_runtime_sa.email}"
}

resource "google_project_iam_member" "vertex_ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.stride_runtime_sa.email}"
}

# 2. Cloud Firestore in Native Mode (Always Free Tier: 1 GiB, 50k reads/day, 20k writes/day)
resource "google_firestore_database" "stride_db" {
  project     = var.project_id
  name        = "(default)"
  location_id = var.region
  type        = "FIRESTORE_NATIVE"
}

# 3. Cloud Run v2 Service (Scale-to-Zero: min_instance_count = 0, concurrency = 36)
resource "google_cloud_run_v2_service" "stride_service" {
  name     = "stride-personal-ai-coach"
  location = var.region

  template {
    service_account                  = google_service_account.stride_runtime_sa.email
    max_instance_request_concurrency = 36

    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }

    containers {
      image = var.container_image
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }
      env {
        name  = "APP_ENV"
        value = "production"
      }
      env {
        name  = "STORAGE_BACKEND"
        value = "firestore"
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }
    }
  }
}

# 4. 3 Free Cloud Scheduler Check-In Jobs (Morning, Midday, Evening)
resource "google_cloud_scheduler_job" "checkin_windows" {
  for_each = {
    morning = "30 7 * * *"
    midday  = "30 12 * * *"
    evening = "0 20 * * *"
  }

  name      = "stride-checkin-${each.key}"
  region    = var.region
  schedule  = each.value
  time_zone = "America/Los_Angeles"

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.stride_service.uri}/api/v1/cron/${each.key}"
    oidc_token {
      service_account_email = google_service_account.stride_runtime_sa.email
    }
  }
}

output "service_url" {
  value = google_cloud_run_v2_service.stride_service.uri
}
