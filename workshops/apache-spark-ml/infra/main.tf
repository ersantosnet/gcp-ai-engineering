locals {
  effective_project_id  = var.create_project ? google_project.workshop[0].project_id : var.project_id
  staging_bucket_name   = var.staging_bucket_name != "" ? var.staging_bucket_name : "${local.effective_project_id}-spark-staging"
  lakehouse_bucket_name = var.lakehouse_bucket_name != "" ? var.lakehouse_bucket_name : "${local.effective_project_id}-lakehouse"
  normalized_folder_id  = trimprefix(var.folder_id, "folders/")
  normalized_billing_id = trimprefix(var.billing_account, "billingAccounts/")
  separate_gpu_region   = var.gpu_region != var.region

  workshop_apis = toset([
    "dataproc.googleapis.com",
    "biglake.googleapis.com",
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "storage.googleapis.com",
    "aiplatform.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "compute.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "serviceusage.googleapis.com",
    "artifactregistry.googleapis.com",
    "monitoring.googleapis.com",
    "dataplex.googleapis.com",
  ])

  workload_sa_roles = toset([
    "roles/dataproc.worker",
    "roles/biglake.admin",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataEditor",
    "roles/bigquery.connectionUser",
    "roles/storage.objectAdmin",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.user",
    "roles/mcp.toolUser",
  ])

  bq_spark_connection_roles = toset([
    "roles/biglake.admin",
    "roles/storage.objectAdmin",
    "roles/bigquery.dataEditor",
  ])

  active_principal_roles = var.active_principal_member != "" ? toset([
    "roles/mcp.toolUser",
    "roles/dataproc.editor",
    "roles/biglake.admin",
    "roles/bigquery.admin",
    "roles/storage.objectAdmin",
    "roles/aiplatform.user",
    "roles/dlp.user",
    "roles/modelarmor.admin",
  ]) : toset([])
}

provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

# ------------------------------------------------------------------------------
# 1. Optional Google Cloud Project & API Activation (16 Required Services)
# ------------------------------------------------------------------------------

resource "google_project" "workshop" {
  count               = var.create_project ? 1 : 0
  name                = var.project_name
  project_id          = var.project_id
  folder_id           = local.normalized_folder_id != "" ? local.normalized_folder_id : null
  org_id              = local.normalized_folder_id == "" && var.org_id != "" ? var.org_id : null
  billing_account     = local.normalized_billing_id != "" ? local.normalized_billing_id : null
  auto_create_network = false
  deletion_policy     = "DELETE"
  labels              = var.labels
}

resource "google_project_service" "workshop_apis" {
  for_each                   = local.workshop_apis
  project                    = local.effective_project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}

# ------------------------------------------------------------------------------
# 2. Custom VPC, Private Google Access Subnets, Shuffle Firewall & Cloud NAT
#    (Compatible with skipDefaultNetworkCreation & vmExternalIpAccess Org Policies)
# ------------------------------------------------------------------------------

resource "google_compute_network" "spark_vpc" {
  project                 = local.effective_project_id
  name                    = var.vpc_name
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Dedicated VPC for Managed Service for Apache Spark sessions, batches, and GPU clusters"

  depends_on = [
    google_project_service.workshop_apis["compute.googleapis.com"],
  ]
}

resource "google_compute_subnetwork" "spark_primary" {
  project                  = local.effective_project_id
  name                     = var.subnet_name
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.spark_vpc.id
  private_ip_google_access = true
  description              = "Primary Private Google Access subnetwork for Managed Spark workloads"
}

resource "google_compute_subnetwork" "spark_gpu_secondary" {
  count                    = local.separate_gpu_region ? 1 : 0
  project                  = local.effective_project_id
  name                     = "spark-ml-${var.gpu_region}"
  ip_cidr_range            = var.gpu_subnet_cidr
  region                   = var.gpu_region
  network                  = google_compute_network.spark_vpc.id
  private_ip_google_access = true
  description              = "Secondary Private Google Access subnetwork for L4 GPU Spark workloads"
}

resource "google_compute_firewall" "spark_internal_shuffle" {
  project     = local.effective_project_id
  name        = "${var.vpc_name}-allow-internal-shuffle"
  network     = google_compute_network.spark_vpc.name
  direction   = "INGRESS"
  priority    = 1000
  description = "Allow all intra-subnet TCP/UDP/ICMP traffic required for Spark executor shuffle, Rabit, and NCCL"

  source_ranges = compact([
    var.subnet_cidr,
    local.separate_gpu_region ? var.gpu_subnet_cidr : "",
  ])

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "icmp"
  }
}

resource "google_compute_router" "spark_router" {
  project = local.effective_project_id
  name    = "${var.vpc_name}-router-${var.region}"
  region  = var.region
  network = google_compute_network.spark_vpc.id
}

resource "google_compute_router_nat" "spark_nat" {
  project                            = local.effective_project_id
  name                               = "${var.vpc_name}-nat-${var.region}"
  router                             = google_compute_router.spark_router.name
  region                             = google_compute_router.spark_router.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}

resource "google_compute_router" "spark_gpu_router" {
  count   = local.separate_gpu_region ? 1 : 0
  project = local.effective_project_id
  name    = "${var.vpc_name}-router-${var.gpu_region}"
  region  = var.gpu_region
  network = google_compute_network.spark_vpc.id
}

resource "google_compute_router_nat" "spark_gpu_nat" {
  count                              = local.separate_gpu_region ? 1 : 0
  project                            = local.effective_project_id
  name                               = "${var.vpc_name}-nat-${var.gpu_region}"
  router                             = google_compute_router.spark_gpu_router[0].name
  region                             = google_compute_router.spark_gpu_router[0].region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}

# ------------------------------------------------------------------------------
# 3. Google Cloud Storage Buckets & BigLake Apache Iceberg REST Catalog
# ------------------------------------------------------------------------------

resource "google_storage_bucket" "staging" {
  project                     = local.effective_project_id
  name                        = local.staging_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_storage
  labels                      = var.labels

  lifecycle_rule {
    condition {
      age = 14
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [
    google_project_service.workshop_apis["storage.googleapis.com"],
  ]
}

resource "google_storage_bucket" "lakehouse" {
  project                     = local.effective_project_id
  name                        = local.lakehouse_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_storage
  labels                      = var.labels

  depends_on = [
    google_project_service.workshop_apis["storage.googleapis.com"],
  ]
}

resource "google_biglake_iceberg_catalog" "lakehouse" {
  provider        = google-beta
  project         = local.effective_project_id
  name            = google_storage_bucket.lakehouse.name
  catalog_type    = "CATALOG_TYPE_GCS_BUCKET"
  credential_mode = "CREDENTIAL_MODE_VENDED_CREDENTIALS"

  depends_on = [
    google_project_service.workshop_apis["biglake.googleapis.com"],
    google_storage_bucket.lakehouse,
  ]
}

# ------------------------------------------------------------------------------
# 4. BigQuery Dataset, Apache Spark Connection & Connection SA IAM
# ------------------------------------------------------------------------------

resource "google_bigquery_dataset" "workshop" {
  project                    = local.effective_project_id
  dataset_id                 = var.bq_dataset_id
  location                   = var.bq_location
  friendly_name              = "Apache Spark ML & Lakehouse AI Engineering Workshop"
  description                = "Medallion tables, VECTOR_SEARCH indexes, and OPTIONS(engine='SPARK') stored procedures"
  delete_contents_on_destroy = var.force_destroy_storage
  labels                     = var.labels

  depends_on = [
    google_project_service.workshop_apis["bigquery.googleapis.com"],
  ]
}

resource "google_bigquery_connection" "spark_connection" {
  project       = local.effective_project_id
  connection_id = var.bq_spark_connection_id
  location      = var.bq_location
  friendly_name = "Spark Lakehouse Stored Procedure Connection"
  description   = "Managed Apache Spark connection for BigQuery Python Spark Stored Procedures"

  spark {}

  depends_on = [
    google_project_service.workshop_apis["bigqueryconnection.googleapis.com"],
    google_project_service.workshop_apis["dataproc.googleapis.com"],
  ]
}

resource "google_project_iam_member" "bq_spark_connection_roles" {
  for_each = local.bq_spark_connection_roles
  project  = local.effective_project_id
  role     = each.value
  member   = "serviceAccount:${google_bigquery_connection.spark_connection.spark[0].service_account_id}"
}

# ------------------------------------------------------------------------------
# 5. Optional Dedicated Spark Workload Service Account & Principal IAM
# ------------------------------------------------------------------------------

resource "google_service_account" "spark_workload" {
  count        = var.create_workload_sa ? 1 : 0
  project      = local.effective_project_id
  account_id   = var.workload_sa_id
  display_name = "Apache Spark ML Workshop Workload Service Account"
  description  = "Opt-in least-privilege service account for Managed Spark sessions, batches, and GPU clusters"

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
  ]
}

resource "google_project_iam_member" "spark_workload_roles" {
  for_each = var.create_workload_sa ? local.workload_sa_roles : toset([])
  project  = local.effective_project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.spark_workload[0].email}"
}

resource "google_project_iam_member" "active_principal_roles" {
  for_each = local.active_principal_roles
  project  = local.effective_project_id
  role     = each.value
  member   = var.active_principal_member

  depends_on = [
    google_project_service.workshop_apis["iam.googleapis.com"],
  ]
}
