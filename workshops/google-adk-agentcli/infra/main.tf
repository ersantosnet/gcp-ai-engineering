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
  workshop_slug           = "google-adk-agentcli"
  workshop_short_name     = "agentcli"
  manage_shared_datasets  = var.manage_shared_datasets
  active_principal_member = var.active_principal_member
  enable_budget_alert     = var.enable_budget_alert
  billing_account         = var.billing_account
  budget_amount_usd       = var.budget_amount_usd
  force_destroy_storage   = var.force_destroy_storage
  labels                  = var.labels

  extra_apis = toset(compact([
    "cloudbuild.googleapis.com",
    "run.googleapis.com",
    "iap.googleapis.com",
    "agentregistry.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    var.enable_gke_autopilot ? "compute.googleapis.com" : "",
    var.enable_gke_autopilot ? "container.googleapis.com" : "",
  ]))

  extra_runtime_sa_roles = toset([
    "roles/artifactregistry.writer",
    "roles/cloudbuild.builds.builder",
    "roles/run.developer",
  ])
}

resource "google_iam_workload_identity_pool" "cicd" {
  count                     = var.enable_wif_cicd ? 1 : 0
  project                   = var.project_id
  workload_identity_pool_id = var.wif_pool_id
  display_name              = "ADK AgentCLI CI/CD Pool"
  description               = "Keyless Workload Identity Federation pool for GitHub Actions CI/CD."

  depends_on = [module.base]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  count                              = var.enable_wif_cicd ? 1 : 0
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.cicd[0].workload_identity_pool_id
  workload_identity_pool_provider_id = var.wif_provider_id
  display_name                       = "GitHub OIDC Provider"
  attribute_condition                = "assertion.repository == '${var.github_repository}'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "wif_impersonation" {
  count              = var.enable_wif_cicd ? 1 : 0
  service_account_id = module.base.runtime_service_account_name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.cicd[0].name}/attribute.repository/${var.github_repository}"
}

# Optional Org-Policy-compliant GKE Autopilot cluster (disabled by default; validated offline per R5).
resource "google_compute_network" "gke_vpc" {
  count                   = var.enable_gke_autopilot ? 1 : 0
  project                 = var.project_id
  name                    = var.gke_vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"

  depends_on = [module.base]
}

resource "google_compute_subnetwork" "gke_subnet" {
  count                    = var.enable_gke_autopilot ? 1 : 0
  project                  = var.project_id
  name                     = "${var.gke_vpc_name}-${var.region}"
  region                   = var.region
  network                  = google_compute_network.gke_vpc[0].id
  ip_cidr_range            = var.gke_subnet_cidr
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "gke-pods"
    ip_cidr_range = var.gke_pods_cidr
  }

  secondary_ip_range {
    range_name    = "gke-services"
    ip_cidr_range = var.gke_services_cidr
  }
}

resource "google_container_cluster" "autopilot" {
  count               = var.enable_gke_autopilot ? 1 : 0
  project             = var.project_id
  name                = var.gke_cluster_name
  location            = var.region
  enable_autopilot    = true
  network             = google_compute_network.gke_vpc[0].id
  subnetwork          = google_compute_subnetwork.gke_subnet[0].id
  deletion_protection = false
  resource_labels     = module.base.common_labels

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods"
    services_secondary_range_name = "gke-services"
  }

  depends_on = [module.base]
}
