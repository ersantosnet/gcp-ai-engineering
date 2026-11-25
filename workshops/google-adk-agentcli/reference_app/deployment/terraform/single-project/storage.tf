# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_storage_bucket" "logs_and_artifacts" {
  project                     = var.project_id
  name                        = "${var.project_id}-${var.project_name}-artifacts"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_storage

  lifecycle_rule {
    condition {
      age = 7
    }
    action {
      type = "Delete"
    }
  }

  labels = {
    workshop = "google-adk"
    app      = var.project_name
  }

  depends_on = [google_project_service.required]
}
