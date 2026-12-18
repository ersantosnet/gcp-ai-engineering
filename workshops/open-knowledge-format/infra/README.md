# Workshop Infrastructure (`infra/`)

Org-Policy-compliant Terraform configuration and Python lifecycle CLIs for **Open Knowledge Format (OKF) v0.3 — Portable AI Knowledge, Attested Computations & Knowledge Catalog**.

## Safety & Org-Policy Invariants

- **Quota-Project Billing:** Both `google` and `google-beta` providers set `user_project_override = true` and `billing_project = var.project_id`.
- **Shared API Safety:** Every `google_project_service` sets `disable_on_destroy = false` and `disable_dependent_services = false` so `terraform destroy` never disables active APIs in shared projects.
- **Validated Inputs:** `project_id` rejects the `"your-gcp-project-id"` placeholder and enforces the Google Cloud project ID regex at `terraform plan` time. `subnet_cidr` defaults to the disjoint RFC 1918 range `10.44.0.0/24` and validates private IPv4 blocks (`/16` to `/28`). `entry_group_id`, `aspect_type_id`, and `dlp_deidentify_template_id` enforce uniform lowercase hyphenated syntax.
- **Zero Static Keys & Least-Privilege IAM:** Uses caller Application Default Credentials (ADC) with zero static service account keys and zero broad project or Dataplex owner bindings. `active_principal_member` is validated to accept only empty or explicit `user:`, `serviceAccount:`, or `group:` email principals. When provided, Terraform grants resource-scoped `roles/compute.networkUser` on `okf-pga-subnet`, `roles/storage.objectAdmin` on the workshop GCS bucket, and `roles/bigquery.dataEditor` on `okf_workshop`, plus least-privilege project roles (`roles/dataplex.catalogEditor`, `roles/bigquery.jobUser`, `roles/aiplatform.user`, `roles/dlp.user`, `roles/modelarmor.admin`, `roles/pubsub.editor`).
- **Locked Storage & Safe Destroy Default:** The staging GCS bucket (`<project_id>-okf-workshop`) enforces `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, `force_destroy = false` by default, and a 14-day delete lifecycle for temporary prefixes (`tmp/`, `exports/`, `metadata_jobs/`, `staging/`).
- **7-Day Dataset TTL:** BigQuery dataset `okf_workshop` sets `default_table_expiration_ms = 604800000` (7 days).
- **DLP vs. Model Armor Split:** Regional Cloud DLP v2 (`okf-workshop-dlp-deid`) lives in Terraform. Regional Model Armor (`okf-workshop-ma-guard`) is provisioned via the Python SDK (`modelarmor.<region>.rep.googleapis.com`) inside `bootstrap_okf.py`, tracked in `okf_lab.ledger`, and deleted cleanly by `teardown_okf.py`. Project-wide Model Armor floor settings are never modified.
- **Zero-Cost Default Notebook VPC & Default-Off Costly Flags:** `create_notebook_network` defaults to `true` to provision `okf-pga-vpc` (`auto_create_subnetworks = false`) and `okf-pga-subnet` (`10.44.0.0/24`, `private_ip_google_access = true`) at `$0/month` idle with zero external IPs. All safety-sensitive or cost-bearing toggles (`force_destroy_bucket`, `enable_network_pga`, `enable_vpc_flow_logs`, and `enable_budget_alert`) default to `false`.

## BigQuery Studio / Colab Enterprise Networking

When uploading and running standalone workshop `.ipynb` notebooks in **BigQuery Studio** or **Colab Enterprise**, configure networking **before uploading notebooks** and attach the Terraform-provisioned Private Google Access subnet:

1. **Enable Opt-In Cloud NAT on `vmExternalIpAccess` Projects:** On projects enforcing `constraints/compute.vmExternalIpAccess`, set `enable_network_pga = true` in `infra/terraform.tfvars` and run `terraform -chdir=infra apply` before uploading notebooks. Private Google Access reaches Google Cloud APIs (`*.googleapis.com`) only, whereas standalone cloud notebooks run Cell 2 `git sparse-checkout` and PyPI installs. Setting `enable_network_pga = true` adds Cloud Router (`okf-pga-router-<region>`) and subnet-scoped Cloud NAT (`okf-pga-nat-<region>`, `LIST_OF_SUBNETWORKS` targeting `okf-pga-subnet`, `ERRORS_ONLY` logging) at approximately `~$0.044/hr` while running (`$0` after `terraform destroy`).
2. **Attach the Private Subnet:** Select VPC `okf-pga-vpc` and subnet `okf-pga-subnet` (`10.44.0.0/24` in `var.region`, default `us-central1`) and keep **Enable public internet access** unchecked so runtimes use private IPs only (`$0/month` idle on Private Google Access).
3. **Shared VPC / Pre-Existing Corporate Networks:** Set `create_notebook_network = false` (with `enable_network_pga = false`) if your organization provides a Shared VPC subnet; Terraform skips VPC/subnet creation and exports empty guarded network outputs.

## Quickstart

Run all commands below from the workshop root (`workshops/open-knowledge-format/`):

```bash
# 1. Authenticate Application Default Credentials and set the quota project
# Add --no-launch-browser when running over SSH / Cloudtop
gcloud auth application-default login
gcloud auth application-default set-quota-project <your-project-id>

# 2. Provision base infrastructure
cp infra/terraform.tfvars.example infra/terraform.tfvars
# Edit infra/terraform.tfvars and set project_id = "<your-project-id>"
# For BigQuery Studio / Colab Enterprise on vmExternalIpAccess projects,
# also set enable_network_pga = true before applying (~$0.044/hr Cloud NAT; $0 after destroy)
terraform -chdir=infra init
terraform -chdir=infra apply
terraform -chdir=infra output

# 3. Preview bootstrap & teardown safely offline (works even if GOOGLE_CLOUD_PROJECT is unset)
uv run python infra/bootstrap_okf.py --dry-run
uv run python infra/teardown_okf.py --dry-run

# 4. Live seed (Acme Retail BigQuery tables, staged OKF v0.3 bundle, Regional Model Armor template)
uv run python infra/bootstrap_okf.py

# 5. Deterministic reverse teardown (preserves shared okf-concept-v03 AspectType by default)
uv run python infra/teardown_okf.py --all
terraform -chdir=infra destroy -var="force_destroy_bucket=true"
```

> [!NOTE]
> Updating your local clone with `git pull --ff-only` does not refresh notebooks already uploaded to BigQuery Studio. Re-upload updated `.ipynb` files after pulling changes.

## Terraform Variables

All variables declared in `infra/variables.tf` are summarized below with their types, defaults, and validation rules.

| Variable | Type | Default | Purpose & Validation |
| :--- | :--- | :--- | :--- |
| `project_id` | `string` | *(required)* | Target Google Cloud project ID; rejects `"your-gcp-project-id"` and enforces `^[a-z][a-z0-9-]{4,28}[a-z0-9]$`. |
| `region` | `string` | `"us-central1"` | Regional location for GCS, Knowledge Catalog EntryGroup/AspectType, Cloud DLP v2, and notebook networking. |
| `bq_location` | `string` | `"US"` | BigQuery multi-region or regional location for `okf_workshop`. |
| `bq_dataset_id` | `string` | `"okf_workshop"` | Project-owned BigQuery dataset holding synthetic Acme Retail tables (7-day table TTL). |
| `entry_group_id` | `string` | `"okf-retail-v03"` | Lowercase hyphenated GA Path A Knowledge Catalog `EntryGroup` ID. |
| `aspect_type_id` | `string` | `"okf-concept-v03"` | Lowercase hyphenated GA Path A custom OKF v0.3 `AspectType` ID. |
| `pubsub_topic_id` | `string` | `"okf-metadata-feeds"` | Pub/Sub topic receiving Knowledge Catalog `metadataFeeds` signature-only notifications. |
| `dlp_deidentify_template_id` | `string` | `"okf-workshop-dlp-deid"` | AIP-122 lowercase hyphenated ID for the regional Cloud DLP v2 de-identification template. |
| `workshop_bucket_name` | `string` | `""` | Optional GCS bucket name override; defaults to `<project_id>-okf-workshop`. |
| `force_destroy_bucket` | `bool` | `false` | Opt-in toggle allowing `terraform destroy` to delete non-empty GCS bucket objects. |
| `manage_shared_datasets` | `bool` | `true` | Manages the `okf_workshop` BigQuery dataset in Terraform state. |
| `create_safety_templates` | `bool` | `true` | Provisions the regional Cloud DLP v2 de-identification template (Model Armor uses the Python SDK). |
| `active_principal_member` | `string` | `""` | Optional IAM member (validated `user:`, `serviceAccount:`, or `group:` email) granted resource-scoped subnet/bucket/dataset roles plus least-privilege project roles. |
| `billing_account_id` | `string` | `""` | Optional Cloud Billing account ID used only when `enable_budget_alert = true`. |
| `monthly_budget_usd` | `number` | `50` | Optional monthly budget alert threshold in USD (`$50`) when `enable_budget_alert = true`. |
| `create_notebook_network` | `bool` | `true` | Provisions a `$0/month` Private Google Access VPC and subnet by default for BigQuery Studio and Colab Enterprise. |
| `vpc_name` | `string` | `"okf-pga-vpc"` | VPC name created when `create_notebook_network = true` or `enable_network_pga = true`. |
| `subnet_name` | `string` | `"okf-pga-subnet"` | Private Google Access subnet name created when `create_notebook_network = true` or `enable_network_pga = true`. |
| `subnet_cidr` | `string` | `"10.44.0.0/24"` | Disjoint RFC 1918 private IPv4 CIDR (`/16` to `/28`) for the Private Google Access notebook subnet. |
| `labels` | `map(string)` | `{workshop = "open-knowledge-format", managed_by = "terraform"}` | Resource labels applied across workshop infrastructure for FinOps attribution. |
| `enable_network_pga` | `bool` | `false` | Opt-in toggle to provision Cloud Router and subnet-scoped Cloud NAT (`~$0.044/hr`) for private outbound GitHub/PyPI egress without VM external IPs. |
| `enable_vpc_flow_logs` | `bool` | `false` | Opt-in toggle to enable VPC Flow Logs on `okf-pga-subnet` (off by default to avoid idle log ingestion charges). |
| `enable_budget_alert` | `bool` | `false` | Opt-in toggle to enable `billingbudgets.googleapis.com` and provision a Cloud Billing budget alert (requires `billing_account_id`). |

## Terraform Outputs

Run `terraform -chdir=infra output` after `apply` to inspect all exported values from `infra/outputs.tf`.

| Output | Description |
| :--- | :--- |
| `workshop_bucket_name` | Org-Policy-compliant GCS bucket holding staged OKF bundles and metadata job artifacts. |
| `bq_dataset_id` | Project-owned BigQuery dataset ID (7-day default table TTL). |
| `entry_group_name` | Knowledge Catalog GA Path A `EntryGroup` resource name (`okf-retail-v03`). |
| `entry_type_name` | Knowledge Catalog GA Path A custom OKF v0.3 `EntryType` resource name (`okf-concept`). |
| `aspect_type_name` | Knowledge Catalog GA Path A custom OKF v0.3 `AspectType` resource name (`okf-concept-v03`). |
| `metadata_feeds_topic_id` | Pub/Sub topic ID for Knowledge Catalog `metadataFeeds` notifications. |
| `dlp_deidentify_template_name` | Regional Cloud DLP v2 de-identification template resource name (empty when `create_safety_templates = false`). |
| `notebook_vpc_name` | Private Google Access VPC name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled). |
| `notebook_subnet_name` | Private Google Access subnet name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled). |
| `notebook_subnet_id` | Resource ID of the Private Google Access notebook subnet (empty when networking is disabled). |
| `cloud_nat_enabled` | Boolean indicating whether opt-in Cloud Router and subnet-scoped Cloud NAT are provisioned on the notebook subnet. |

## Lifecycle CLI Flags

Both Python lifecycle CLIs run from the workshop root via `uv run python infra/<script>.py` and support offline dry-run inspection without active cloud credentials.

| Script | Flag | Default | Behavior |
| :--- | :--- | :--- | :--- |
| `infra/bootstrap_okf.py` | `--dry-run` | `false` | Prints planned bootstrap actions without invoking GCP APIs (exits `0` even if `GOOGLE_CLOUD_PROJECT` is unset). |
| `infra/bootstrap_okf.py` | `--print-plan` | `false` | Prints the numbered bootstrap plan and exits `0` without calling cloud APIs. |
| `infra/teardown_okf.py` | `--owner <tag>` | `infra_bootstrap` | Tears down active ledger resources created by a single owner tag. |
| `infra/teardown_okf.py` | `--all` | `false` | Tears down active resources across all owner tags recorded in `.okf_lab_state.json`. |
| `infra/teardown_okf.py` | `--include-shared-aspect` | `false` | Includes the shared `okf-concept-v03` `AspectType` in teardown (preserved by default). |
| `infra/teardown_okf.py` | `--dry-run` | `false` | Lists tracked resources in reverse-dependency order without calling GCP delete APIs and prints `remaining_active: <N>`. |

## Enabled Google Cloud APIs

Every `google_project_service` resource in `infra/main.tf` sets `disable_on_destroy = false`, so `terraform -chdir=infra destroy` never disables shared project APIs.

<details>
<summary>View all 13 core APIs and 1 optional opt-in API</summary>

### Core Workshop APIs (13)

- `dataplex.googleapis.com`
- `datalineage.googleapis.com`
- `bigquery.googleapis.com`
- `bigquerystorage.googleapis.com`
- `storage.googleapis.com`
- `aiplatform.googleapis.com`
- `dlp.googleapis.com`
- `modelarmor.googleapis.com`
- `pubsub.googleapis.com`
- `compute.googleapis.com`
- `serviceusage.googleapis.com`
- `iam.googleapis.com`
- `cloudresourcemanager.googleapis.com`

### Optional Opt-In API (1, disabled by default)

- `billingbudgets.googleapis.com` (`enable_budget_alert = true`)

</details>

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
