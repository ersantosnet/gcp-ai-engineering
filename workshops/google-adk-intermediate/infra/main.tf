# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

provider "google-beta" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

module "base" {
  source = "../../google-adk-shared/infra/modules/base"

  project_id              = var.project_id
  region                  = var.region
  bq_location             = var.bq_location
  workshop_slug           = "google-adk-intermediate"
  workshop_short_name     = "intermediate"
  manage_shared_datasets  = var.manage_shared_datasets
  active_principal_member = var.active_principal_member
  enable_budget_alert     = var.enable_budget_alert
  billing_account         = var.billing_account
  budget_amount_usd       = var.budget_amount_usd
  force_destroy_storage   = var.force_destroy_storage
  labels                  = var.labels

  extra_apis = toset([
    "dlp.googleapis.com",
    "dataplex.googleapis.com",
    "pubsub.googleapis.com",
    "eventarc.googleapis.com",
  ])

  extra_runtime_sa_roles = toset([
    "roles/dlp.user",
    "roles/dataplex.metadataReader",
    "roles/pubsub.subscriber",
    "roles/pubsub.publisher",
    "roles/eventarc.publisher",
  ])
}

resource "google_pubsub_topic" "pipeline_alerts" {
  project = var.project_id
  name    = var.pubsub_topic_id
  labels  = module.base.common_labels

  depends_on = [module.base]
}

resource "google_pubsub_subscription" "pipeline_alerts_sub" {
  project                    = var.project_id
  name                       = var.pubsub_subscription_id
  topic                      = google_pubsub_topic.pipeline_alerts.id
  message_retention_duration = "86400s"
  ack_deadline_seconds       = 30
  labels                     = module.base.common_labels
}

resource "google_eventarc_message_bus" "triage_decisions" {
  project        = var.project_id
  location       = var.region
  message_bus_id = var.eventarc_bus_id
  display_name   = "ADK Intermediate Triage Decisions Bus"
  labels         = module.base.common_labels

  depends_on = [module.base]
}

resource "google_data_loss_prevention_deidentify_template" "thelook_pii" {
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_template_id
  display_name = "ADK TheLook PII De-Identification Template"
  description  = "Replaces detected PII infoTypes with [INFO_TYPE] tokens before model or Model Armor handoff."

  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }

  depends_on = [module.base]
}

resource "google_dataplex_aspect_type" "data_sensitivity" {
  count          = var.enable_knowledge_catalog_aspect ? 1 : 0
  project        = var.project_id
  location       = "global"
  aspect_type_id = var.aspect_type_id
  display_name   = "ADK Workshop Data Sensitivity"
  description    = "Metadata sensitivity classification attached to copied TheLook tables in adk_workshop."
  labels         = module.base.common_labels

  metadata_template = jsonencode({
    type = "record"
    name = "DataSensitivity"
    recordFields = [
      {
        name  = "classification"
        type  = "string"
        index = 1
        annotations = {
          description = "Sensitivity tier: PUBLIC, INTERNAL, or RESTRICTED_PII."
        }
      },
      {
        name  = "pii_columns"
        type  = "string"
        index = 2
        annotations = {
          description = "Comma-separated list of columns requiring Cloud DLP de-identification."
        }
      },
    ]
  })

  depends_on = [module.base]
}
