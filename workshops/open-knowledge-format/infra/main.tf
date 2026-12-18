# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

locals {
  workshop_bucket_name = var.workshop_bucket_name != "" ? var.workshop_bucket_name : "${var.project_id}-okf-workshop"

  core_workshop_apis = toset([
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "storage.googleapis.com",
    "aiplatform.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "pubsub.googleapis.com",
    "compute.googleapis.com",
    "serviceusage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])

  optional_apis = var.enable_budget_alert ? toset(["billingbudgets.googleapis.com"]) : toset([])

  workshop_apis              = setunion(local.core_workshop_apis, local.optional_apis)
  provision_notebook_network = var.create_notebook_network || var.enable_network_pga

  active_principal_roles = var.active_principal_member != "" ? toset([
    "roles/dataplex.catalogEditor",
    "roles/bigquery.jobUser",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.admin",
    "roles/pubsub.editor",
  ]) : toset([])
}

# Both providers set user_project_override = true and billing_project = var.project_id
# so user ADC quota-project billing works cleanly across Dataplex, BigQuery, and Cloud DLP.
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

# ------------------------------------------------------------------------------
# 1. API Enablement (Never disables shared project services on destroy)
# ------------------------------------------------------------------------------

resource "google_project_service" "workshop_apis" {
  for_each                   = local.workshop_apis
  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# ------------------------------------------------------------------------------
# 2. Org-Policy-Compliant GCS Bucket (UBLA + Enforced PAP, 14-Day Lifecycle)
# ------------------------------------------------------------------------------

resource "google_storage_bucket" "workshop_assets" {
  project                     = var.project_id
  name                        = local.workshop_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_bucket
  labels                      = var.labels

  lifecycle_rule {
    condition {
      age            = 14
      matches_prefix = ["tmp/", "exports/", "metadata_jobs/", "staging/"]
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [
    google_project_service.workshop_apis["storage.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 3. BigQuery Dataset (7-Day Default Table TTL)
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "workshop" {
  count                       = var.manage_shared_datasets ? 1 : 0
  project                     = var.project_id
  dataset_id                  = var.bq_dataset_id
  location                    = var.bq_location
  friendly_name               = "Open Knowledge Format (OKF v0.3) Workshop"
  description                 = "Synthetic Acme Retail tables for OKF v0.3 attested computations with 7-day table expiration."
  default_table_expiration_ms = 604800000
  delete_contents_on_destroy  = true
  labels                      = var.labels

  depends_on = [
    google_project_service.workshop_apis["bigquery.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 4. Knowledge Catalog GA Path A EntryGroup, EntryType & Custom OKF v0.3 AspectType
# ------------------------------------------------------------------------------

resource "google_dataplex_entry_group" "okf_retail" {
  project        = var.project_id
  location       = var.region
  entry_group_id = var.entry_group_id
  display_name   = "OKF v0.3 Retail Knowledge Bundle"
  description    = "GA Path A EntryGroup storing portable OKF v0.3 retail concepts."
  labels         = var.labels

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
  ]
}

resource "google_dataplex_entry_type" "okf_concept" {
  project       = var.project_id
  location      = var.region
  entry_type_id = "okf-concept"
  display_name  = "OKF v0.3 Concept"
  description   = "Custom Knowledge Catalog EntryType representing a portable OKF v0.3 concept document."
  platform      = "OKF v0.3"
  system        = "Open Knowledge Format"
  type_aliases  = ["okf-concept"]
  labels        = var.labels

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
  ]
}

resource "google_dataplex_aspect_type" "okf_concept" {
  project        = var.project_id
  location       = var.region
  aspect_type_id = var.aspect_type_id
  display_name   = "OKF v0.3 Concept Metadata"
  description    = "Custom Knowledge Catalog AspectType storing OKF v0.3 provenance, trust, freshness, lifecycle, computation, and extension fields."
  labels         = var.labels

  metadata_template = jsonencode({
    type = "record"
    name = "okf_concept_v03"
    recordFields = [
      {
        name  = "concept_id"
        type  = "string"
        index = 1
        annotations = {
          displayName = "Concept ID"
          description = "POSIX relative OKF concept identifier without the .md suffix."
        }
        constraints = {
          required = true
        }
      },
      {
        name  = "rel_path"
        type  = "string"
        index = 2
        annotations = {
          displayName = "Relative Path"
          description = "POSIX bundle-relative path of the OKF concept Markdown file."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "type"
        type  = "string"
        index = 3
        annotations = {
          displayName = "Concept Type"
          description = "OKF v0.3 concept type string (sole required concept frontmatter key)."
        }
        constraints = {
          required = true
        }
      },
      {
        name  = "status"
        type  = "string"
        index = 4
        annotations = {
          displayName = "Lifecycle Status"
          description = "Normalized OKF lifecycle status (stable, draft, deprecated, or unknown)."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "trust_tier"
        type  = "string"
        index = 5
        annotations = {
          displayName = "Derived Trust Tier"
          description = "Trust tier derived strictly from current verifications (human-reviewed, machine-confirmed, unverified)."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "generated_by"
        type  = "string"
        index = 6
        annotations = {
          displayName = "Generated By"
          description = "OKF actor or producer identifier recorded in generated.by."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "generated_at"
        type  = "string"
        index = 7
        annotations = {
          displayName = "Generated At"
          description = "RFC 3339 timestamp of the last substantive content change."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "stale_after"
        type  = "string"
        index = 8
        annotations = {
          displayName = "Stale After"
          description = "Absolute RFC 3339 freshness boundary."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "superseded_by"
        type  = "string"
        index = 9
        annotations = {
          displayName = "Superseded By"
          description = "Replacement concept path when status is deprecated."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "sources_json"
        type  = "string"
        index = 10
        annotations = {
          displayName = "Sources JSON"
          description = "Serialized OKF sources[] provenance list with credibility signals."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "verified_json"
        type  = "string"
        index = 11
        annotations = {
          displayName = "Verified JSON"
          description = "Serialized OKF verified[] actor and timestamp event list."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "computation_json"
        type  = "string"
        index = 12
        annotations = {
          displayName = "Computation Contract JSON"
          description = "Serialized Attested Computation contract fields (runtime, parameters, computation, executor, attester)."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "tags_json"
        type  = "string"
        index = 13
        annotations = {
          displayName = "Tags JSON"
          description = "Serialized original OKF tags[] list preserved alongside normalized entry labels."
        }
        constraints = {
          required = false
        }
      },
      {
        name  = "extensions_json"
        type  = "string"
        index = 14
        annotations = {
          displayName = "Extensions JSON"
          description = "Serialized x-* producer extension keys preserved verbatim."
        }
        constraints = {
          required = false
        }
      },
    ]
  })

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 5. Pub/Sub Topic for Knowledge Catalog metadataFeeds (Signature-Only Payloads)
# ------------------------------------------------------------------------------

resource "google_pubsub_topic" "metadata_feeds" {
  project                    = var.project_id
  name                       = var.pubsub_topic_id
  message_retention_duration = "86400s"
  labels                     = var.labels

  depends_on = [
    google_project_service.workshop_apis["pubsub.googleapis.com"],
  ]
}

resource "google_project_service_identity" "dataplex_sa" {
  provider = google-beta
  project  = var.project_id
  service  = "dataplex.googleapis.com"

  depends_on = [
    google_project_service.workshop_apis["dataplex.googleapis.com"],
    google_project_service.workshop_apis["serviceusage.googleapis.com"],
  ]
}

resource "google_pubsub_topic_iam_member" "dataplex_publisher" {
  for_each = toset([
    "roles/pubsub.publisher",
    "roles/pubsub.viewer",
  ])
  project = var.project_id
  topic   = google_pubsub_topic.metadata_feeds.name
  role    = each.value
  member  = "serviceAccount:${google_project_service_identity.dataplex_sa.email}"

  depends_on = [
    google_pubsub_topic.metadata_feeds,
    google_project_service_identity.dataplex_sa,
  ]
}

# ------------------------------------------------------------------------------
# 6. Regional Safety Split (Cloud DLP v2 in Terraform; Model Armor via Python SDK)
# ------------------------------------------------------------------------------

resource "google_data_loss_prevention_deidentify_template" "okf_dlp" {
  count        = var.create_safety_templates ? 1 : 0
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = var.dlp_deidentify_template_id
  display_name = "OKF Workshop PII De-Identification Template"
  description  = "Replaces detected PII infoTypes with [INFO_TYPE] tokens strictly before Regional Model Armor screening."

  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }

  depends_on = [
    google_project_service.workshop_apis["dlp.googleapis.com"],
  ]
}

# Safety Provisioning Split:
# - Regional Model Armor template (okf-workshop-ma-guard) is created idempotently via
#   modelarmor_v1.ModelArmorClient (modelarmor.<region>.rep.googleapis.com) inside
#   infra/bootstrap_okf.py, tracked in okf_lab.ledger, and deleted cleanly by
#   infra/teardown_okf.py. Project-wide Model Armor floor settings are never modified.

# ------------------------------------------------------------------------------
# 7. Private Google Access Notebook VPC, Opt-In Cloud NAT & Budget Alert
# ------------------------------------------------------------------------------

resource "google_compute_network" "pga_vpc" {
  count                   = local.provision_notebook_network ? 1 : 0
  project                 = var.project_id
  name                    = var.vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Private Google Access VPC ($0/mo idle) compatible with restricted Org Policies for BigQuery Studio and Colab Enterprise runtimes."

  depends_on = [
    google_project_service.workshop_apis["compute.googleapis.com"],
  ]
}

resource "google_compute_subnetwork" "pga_subnet" {
  count                    = local.provision_notebook_network ? 1 : 0
  project                  = var.project_id
  name                     = var.subnet_name
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.pga_vpc[0].id
  private_ip_google_access = true

  dynamic "log_config" {
    for_each = var.enable_vpc_flow_logs ? [1] : []
    content {
      aggregation_interval = "INTERVAL_5_SEC"
      flow_sampling        = 0.5
      metadata             = "INCLUDE_ALL_METADATA"
    }
  }
}

resource "google_compute_subnetwork_iam_member" "active_principal_network_user" {
  count      = var.active_principal_member != "" && local.provision_notebook_network ? 1 : 0
  project    = var.project_id
  region     = var.region
  subnetwork = google_compute_subnetwork.pga_subnet[0].name
  role       = "roles/compute.networkUser"
  member     = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    google_compute_subnetwork.pga_subnet,
  ]
}

resource "google_compute_router" "pga_router" {
  count   = var.enable_network_pga ? 1 : 0
  project = var.project_id
  name    = "okf-pga-router-${var.region}"
  region  = var.region
  network = google_compute_network.pga_vpc[0].id
}

resource "google_compute_router_nat" "pga_nat" {
  count                              = var.enable_network_pga ? 1 : 0
  project                            = var.project_id
  name                               = "okf-pga-nat-${var.region}"
  router                             = google_compute_router.pga_router[0].name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "LIST_OF_SUBNETWORKS"

  subnetwork {
    name                    = google_compute_subnetwork.pga_subnet[0].id
    source_ip_ranges_to_nat = ["ALL_IP_RANGES"]
  }

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

resource "google_billing_budget" "workshop_budget" {
  count           = var.enable_budget_alert && var.billing_account_id != "" ? 1 : 0
  billing_account = var.billing_account_id
  display_name    = "Open Knowledge Format (OKF v0.3) Workshop Budget"

  budget_filter {
    projects = ["projects/${var.project_id}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }

  threshold_rules {
    threshold_percent = 0.9
  }

  depends_on = [
    google_project_service.workshop_apis["billingbudgets.googleapis.com"],
  ]
}

# ------------------------------------------------------------------------------
# 8. Optional Active Principal Least-Privilege IAM Bindings (Zero Static Keys)
# ------------------------------------------------------------------------------

resource "google_project_iam_member" "active_principal_roles" {
  for_each = local.active_principal_roles
  project  = var.project_id
  role     = each.value
  member   = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
  ]
}

resource "google_storage_bucket_iam_member" "active_principal_bucket_objects" {
  count  = var.active_principal_member != "" ? 1 : 0
  bucket = google_storage_bucket.workshop_assets.name
  role   = "roles/storage.objectAdmin"
  member = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    google_storage_bucket.workshop_assets,
  ]
}

resource "google_bigquery_dataset_iam_member" "active_principal_dataset_editor" {
  count      = var.active_principal_member != "" && var.manage_shared_datasets ? 1 : 0
  project    = var.project_id
  dataset_id = google_bigquery_dataset.workshop[0].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
    google_bigquery_dataset.workshop,
  ]
}
