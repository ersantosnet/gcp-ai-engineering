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
  workshop_slug           = "google-adk-advanced"
  workshop_short_name     = "advanced"
  manage_shared_datasets  = var.manage_shared_datasets
  active_principal_member = var.active_principal_member
  enable_budget_alert     = var.enable_budget_alert
  billing_account         = var.billing_account
  budget_amount_usd       = var.budget_amount_usd
  force_destroy_storage   = var.force_destroy_storage
  labels                  = var.labels

  extra_apis = toset(compact([
    "modelarmor.googleapis.com",
    "dlp.googleapis.com",
    "secretmanager.googleapis.com",
    "pubsub.googleapis.com",
    "eventarc.googleapis.com",
    "run.googleapis.com",
    "agentregistry.googleapis.com",
    "networkservices.googleapis.com",
    "networksecurity.googleapis.com",
    var.enable_spanner ? "spanner.googleapis.com" : "",
  ]))

  extra_runtime_sa_roles = toset([
    "roles/modelarmor.user",
    "roles/dlp.user",
    "roles/secretmanager.secretAccessor",
    "roles/pubsub.publisher",
    "roles/pubsub.subscriber",
    "roles/eventarc.publisher",
  ])
}

resource "google_secret_manager_secret" "thelook_demo" {
  project   = var.project_id
  secret_id = var.placeholder_secret_id
  labels    = module.base.common_labels

  replication {
    auto {}
  }

  depends_on = [module.base]
}

resource "google_secret_manager_secret_version" "thelook_demo_placeholder" {
  secret      = google_secret_manager_secret.thelook_demo.id
  secret_data = "placeholder-demo-token-replace-locally"
}

resource "google_pubsub_topic" "ambient_events" {
  project = var.project_id
  name    = var.ambient_pubsub_topic_id
  labels  = module.base.common_labels

  depends_on = [module.base]
}

resource "google_pubsub_subscription" "ambient_events_sub" {
  project                    = var.project_id
  name                       = var.ambient_pubsub_subscription_id
  topic                      = google_pubsub_topic.ambient_events.id
  message_retention_duration = "86400s"
  ack_deadline_seconds       = 30
  labels                     = module.base.common_labels
}

resource "google_eventarc_message_bus" "ambient_events" {
  project        = var.project_id
  location       = var.region
  message_bus_id = var.eventarc_bus_id
  display_name   = "ADK Advanced Ambient Events Bus"
  labels         = module.base.common_labels

  depends_on = [module.base]
}

resource "google_data_loss_prevention_inspect_template" "thelook_pii" {
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_inspect_template_id
  display_name = "ADK Advanced TheLook PII Inspect Template"
  description  = "Inspects emails, phone numbers, SSNs, and payment cards for SDP and DLP-first guardrails."

  inspect_config {
    info_types {
      name = "EMAIL_ADDRESS"
    }
    info_types {
      name = "PHONE_NUMBER"
    }
    info_types {
      name = "US_SOCIAL_SECURITY_NUMBER"
    }
    info_types {
      name = "CREDIT_CARD_NUMBER"
    }
  }

  depends_on = [module.base]
}

resource "google_data_loss_prevention_deidentify_template" "thelook_pii" {
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_deidentify_template_id
  display_name = "ADK Advanced TheLook PII De-Identification Template"
  description  = "Replaces detected PII infoTypes with [INFO_TYPE] tokens before Regional Model Armor screening."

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

resource "google_storage_bucket_object" "thelook_policies" {
  for_each     = fileset("${path.module}/../data/thelook_policies", "*.md")
  name         = "rag_policies/${each.value}"
  bucket       = module.base.artifacts_bucket_name
  source       = "${path.module}/../data/thelook_policies/${each.value}"
  content_type = "text/markdown"
}

# Optional Spanner instance for l04_5_spanner_operational_data_and_vector_search (D10).
# Disabled by default and excluded from tests/live_smoke.txt.
resource "google_spanner_instance" "thelook_ops" {
  count                        = var.enable_spanner ? 1 : 0
  project                      = var.project_id
  name                         = var.spanner_instance_id
  config                       = "regional-${var.region}"
  display_name                 = "ADK Advanced TheLook Ops"
  instance_type                = var.spanner_use_free_trial ? "FREE_INSTANCE" : "PROVISIONED"
  processing_units             = var.spanner_use_free_trial ? null : 100
  default_backup_schedule_type = "NONE"
  force_destroy                = var.force_destroy_storage
  labels                       = module.base.common_labels

  depends_on = [module.base]
}

resource "google_spanner_database" "thelook_orders" {
  count               = var.enable_spanner ? 1 : 0
  project             = var.project_id
  instance            = google_spanner_instance.thelook_ops[0].name
  name                = var.spanner_database_id
  deletion_protection = false
}

# Governance safety note:
# - Regional Model Armor templates (modelarmor.<REGION>.rep.googleapis.com) are created per-lesson
#   with teardown ledger tracking; project-wide Model Armor floor settings are NEVER mutated here.
# - Preview Agent Identity, Agent Registry, Agent Gateway, Semantic Governance NLC, and opt-in
#   google_vertex_ai_reasoning_engine examples live under infra/manifests/.
