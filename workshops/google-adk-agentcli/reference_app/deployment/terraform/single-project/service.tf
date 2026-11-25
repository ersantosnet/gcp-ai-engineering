# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_artifact_registry_repository" "agent_images" {
  project       = var.project_id
  location      = var.region
  repository_id = "${var.project_name}-images"
  format        = "DOCKER"
  description   = "Container registry for TheLook Analyst Stage 4 deployments."

  labels = {
    workshop = "google-adk"
    app      = var.project_name
  }

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset" "agent_analytics" {
  project                    = var.project_id
  dataset_id                 = "agent_analytics"
  location                   = "US"
  description                = "ADK BigQueryAgentAnalyticsPlugin telemetry dataset (agent_events)."
  default_table_expiration_ms = 604800000

  labels = {
    workshop = "google-adk"
    app      = var.project_name
  }

  depends_on = [google_project_service.required]
}
