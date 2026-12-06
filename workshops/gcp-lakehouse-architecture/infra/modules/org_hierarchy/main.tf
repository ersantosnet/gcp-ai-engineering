# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 8.0.0"
    }
  }
}

locals {
  has_org                 = var.organization_id != ""
  org_parent              = local.has_org ? "organizations/${var.organization_id}" : ""
  manage_folders          = var.create_folders && local.has_org
  manage_split_projects   = var.create_compute_storage_projects && local.manage_folders && var.billing_account_id != "" && var.storage_project_id != "" && var.compute_project_id != ""
  manage_constraints      = var.create_custom_constraints && local.has_org
  manage_pam              = var.create_pam_entitlement && length(var.pam_eligible_principals) > 0
  create_access_policy    = var.create_vpc_sc_dry_run && var.existing_access_policy_name == "" && local.has_org
  manage_dry_run          = var.create_vpc_sc_dry_run && (var.existing_access_policy_name != "" || local.has_org) && var.project_number != ""
  effective_access_policy = var.existing_access_policy_name != "" ? var.existing_access_policy_name : (local.create_access_policy ? "accessPolicies/${google_access_context_manager_access_policy.lakehouse[0].name}" : "")

  # Knowledge Catalog (Dataplex) requires dual-listing bigquery.googleapis.com and
  # storage.googleapis.com inside the same VPC-SC perimeter.
  vpc_sc_restricted_services = [
    "aiplatform.googleapis.com",
    "biglake.googleapis.com",
    "bigquery.googleapis.com",
    "datalineage.googleapis.com",
    "dataplex.googleapis.com",
    "dlp.googleapis.com",
    "secretmanager.googleapis.com",
    "storage.googleapis.com",
  ]
}

# ------------------------------------------------------------------------------
# 1. Optional Folder & Compute-vs-Storage Split Project Hierarchy (Lesson 02.1)
# ------------------------------------------------------------------------------

resource "google_folder" "lakehouse_root" {
  count               = local.manage_folders ? 1 : 0
  display_name        = "${var.folder_display_prefix}-root"
  parent              = local.org_parent
  deletion_protection = false
  deletion_policy     = "DELETE"
}

resource "google_folder" "platform_storage" {
  count               = local.manage_folders ? 1 : 0
  display_name        = "${var.folder_display_prefix}-platform-storage"
  parent              = google_folder.lakehouse_root[0].name
  deletion_protection = false
  deletion_policy     = "DELETE"
}

resource "google_folder" "domain_compute" {
  count               = local.manage_folders ? 1 : 0
  display_name        = "${var.folder_display_prefix}-domain-compute"
  parent              = google_folder.lakehouse_root[0].name
  deletion_protection = false
  deletion_policy     = "DELETE"
}

resource "google_project" "storage_host" {
  count               = local.manage_split_projects ? 1 : 0
  name                = "Lakehouse Storage Host"
  project_id          = var.storage_project_id
  folder_id           = trimprefix(google_folder.platform_storage[0].name, "folders/")
  billing_account     = trimprefix(var.billing_account_id, "billingAccounts/")
  auto_create_network = false
  deletion_policy     = "DELETE"
  labels              = merge(var.labels, { role = "storage-host" })
}

resource "google_project" "compute_domain" {
  count               = local.manage_split_projects ? 1 : 0
  name                = "Lakehouse Domain Compute"
  project_id          = var.compute_project_id
  folder_id           = trimprefix(google_folder.domain_compute[0].name, "folders/")
  billing_account     = trimprefix(var.billing_account_id, "billingAccounts/")
  auto_create_network = false
  deletion_policy     = "DELETE"
  labels              = merge(var.labels, { role = "domain-compute" })
}

# ------------------------------------------------------------------------------
# 2. Custom Org Policy Constraint Templates (Analytics Hub, Dataplex, Lineage)
# ------------------------------------------------------------------------------

resource "google_org_policy_custom_constraint" "analyticshub_require_description" {
  count           = local.manage_constraints ? 1 : 0
  name            = "custom.lakehouseAnalyticsHubRequireDescription"
  parent          = local.org_parent
  action_type     = "ALLOW"
  condition       = "resource.description.size() > 0"
  method_types    = ["CREATE", "UPDATE"]
  resource_types  = ["analyticshub.googleapis.com/DataExchange"]
  display_name    = "Require description on Analytics Hub Data Exchanges"
  description     = "Ensures every Analytics Hub Data Exchange carries an ownership and scope description."
  deletion_policy = "DELETE"
}

resource "google_org_policy_custom_constraint" "dataplex_require_aspect_description" {
  count           = local.manage_constraints ? 1 : 0
  name            = "custom.lakehouseDataplexRequireAspectDescription"
  parent          = local.org_parent
  action_type     = "ALLOW"
  condition       = "resource.description.size() > 0"
  method_types    = ["CREATE", "UPDATE"]
  resource_types  = ["dataplex.googleapis.com/AspectType"]
  display_name    = "Require description on Knowledge Catalog AspectTypes"
  description     = "Ensures every Knowledge Catalog AspectType documents schema semantics before publication."
  deletion_policy = "DELETE"
}

resource "google_org_policy_custom_constraint" "lineage_require_process_display_name" {
  count           = local.manage_constraints ? 1 : 0
  name            = "custom.lakehouseLineageRequireProcessName"
  parent          = local.org_parent
  action_type     = "ALLOW"
  condition       = "resource.displayName.size() > 0"
  method_types    = ["CREATE", "UPDATE"]
  resource_types  = ["datalineage.googleapis.com/Process"]
  display_name    = "Require displayName on Data Lineage Processes"
  description     = "Ensures OpenLineage and Data Lineage process entities expose human-readable names for RCA."
  deletion_policy = "DELETE"
}

# ------------------------------------------------------------------------------
# 3. Privileged Access Manager (PAM) Just-in-Time Entitlement (Lesson 02.2)
# ------------------------------------------------------------------------------

resource "google_project_service" "pam_api" {
  count                      = local.manage_pam ? 1 : 0
  project                    = var.project_id
  service                    = "privilegedaccessmanager.googleapis.com"
  disable_dependent_services = false
  disable_on_destroy         = false
}

resource "google_privileged_access_manager_entitlement" "lakehouse_jit_admin" {
  count                = local.manage_pam ? 1 : 0
  entitlement_id       = var.pam_entitlement_id
  parent               = "projects/${var.project_id}"
  location             = "global"
  max_request_duration = var.pam_max_request_duration
  deletion_policy      = "DELETE"

  eligible_users {
    principals = toset(var.pam_eligible_principals)
  }

  privileged_access {
    gcp_iam_access {
      resource      = "//cloudresourcemanager.googleapis.com/projects/${var.project_id}"
      resource_type = "cloudresourcemanager.googleapis.com/Project"

      role_bindings {
        role = "roles/biglake.admin"
      }
    }
  }

  requester_justification_config {
    unstructured {}
  }

  dynamic "approval_workflow" {
    for_each = length(var.pam_approver_principals) > 0 ? [1] : []
    content {
      manual_approvals {
        require_approver_justification = true
        steps {
          approvals_needed = 1
          approvers {
            principals = toset(var.pam_approver_principals)
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.pam_api,
  ]
}

# ------------------------------------------------------------------------------
# 4. VPC Service Controls Dry-Run Policy & Perimeter Template (Lesson 02.3)
# ------------------------------------------------------------------------------

resource "google_access_context_manager_access_policy" "lakehouse" {
  count           = local.create_access_policy ? 1 : 0
  parent          = local.org_parent
  title           = "${var.folder_display_prefix}-vpc-sc-policy"
  deletion_policy = "DELETE"
}

resource "google_access_context_manager_service_perimeter" "lakehouse_dry_run" {
  count                     = local.manage_dry_run ? 1 : 0
  parent                    = local.effective_access_policy
  name                      = "${local.effective_access_policy}/servicePerimeters/lakehouse_ws_dry_run"
  title                     = "Lakehouse Workshop Dry-Run Perimeter"
  description               = "Dry-Run VPC-SC perimeter monitoring BigQuery, GCS, BigLake, Knowledge Catalog, Data Lineage, DLP, and Secret Manager."
  perimeter_type            = "PERIMETER_TYPE_REGULAR"
  use_explicit_dry_run_spec = true
  deletion_policy           = "DELETE"

  spec {
    resources           = ["projects/${var.project_number}"]
    restricted_services = local.vpc_sc_restricted_services
  }
}
