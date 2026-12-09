# Workshop Infrastructure (`infra/`)

Org-Policy-compliant Terraform configuration and Python lifecycle CLIs for **Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents**.

## Safety & Org-Policy Invariants

- **Quota-Project Billing:** Both `google` and `google-beta` providers set `user_project_override = true` and `billing_project = var.project_id`.
- **Shared API Safety & One-Way Activation:** Every `google_project_service` sets `disable_on_destroy = false` so `terraform destroy` never disables active APIs in shared projects. Core API enablement includes `compute.googleapis.com`, `dataform.googleapis.com`, and `bigqueryunified.googleapis.com` for BigQuery Studio Python notebooks; enabling `bigqueryunified.googleapis.com` and `dataform.googleapis.com` activates transitive BigQuery Studio / Dataform service dependencies and remains enabled after `terraform destroy`.
- **Validated Inputs:** `project_id` rejects the `"your-gcp-project-id"` placeholder and enforces the Google Cloud project ID regex at `terraform plan` time. `subnet_cidr` enforces valid RFC 1918 private IPv4 ranges (`10.0.0.0/8`, `172.16.0.0/12`, or `192.168.0.0/16`) with prefix lengths `/16`–`/28`.
- **Zero Static Keys & Subnet-Scoped Network IAM:** Uses caller ADC and Google-managed BigQuery Cloud Resource connections (`kc_ai_conn`); zero `google_service_account_key` resources. When `active_principal_member` is provided, Terraform grants strictly subnet-scoped `roles/compute.networkUser` on `kc-ai-pga-subnet` (never project-wide `roles/compute.networkAdmin`).
- **Locked Storage:** GCS bucket enforces `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and a 14-day delete lifecycle for temporary prefixes.
- **7-Day Dataset TTL:** `kc_ai_workshop` sets `default_table_expiration_ms = 604800000` (7 days).
- **DLP vs. Model Armor Split:** Regional Cloud DLP v2 (`kc-ai-workshop-dlp-deid`) lives in Terraform. Regional Model Armor (`kc-ai-workshop-ma-guard`) is provisioned via the Python SDK (`modelarmor.<region>.rep.googleapis.com`) inside `bootstrap_knowledge_catalog.py`, tracked in `kc_ai_lab.ledger`, and deleted cleanly by `teardown_knowledge_catalog.py`. Project-wide Model Armor floor settings are never modified.
- **Zero-Cost Default Notebook VPC & Default-Off Costly Flags:** `create_notebook_network` defaults to `true` to provision `kc-ai-pga-vpc` (`auto_create_subnetworks = false`) and `kc-ai-pga-subnet` (`private_ip_google_access = true`) at \$0/month idle with zero external IPs. All costly or licensed opt-in toggles (`enable_alloydb`, `enable_cloud_sql`, `enable_spanner`, `enable_looker_bridge`, `enable_vertex_ai_search`, `enable_budget_alert`, `enable_vpc_flow_logs`, and `enable_network_pga`) default to `false`.

## BigQuery Studio / Colab Enterprise Networking

When uploading and running standalone workshop `.ipynb` notebooks in **BigQuery Studio** or **Colab Enterprise**, configure networking **before uploading notebooks** and select the Terraform-provisioned Private Google Access network in the **Choose networking configuration** dialog:

1. **Enable Opt-In Cloud NAT Before Uploading Notebooks (`vmExternalIpAccess` Projects):** On projects enforcing `constraints/compute.vmExternalIpAccess`, set **`enable_network_pga = true`** in `infra/terraform.tfvars` and run `terraform -chdir=infra apply` (or `terraform apply` from `infra/`) **before uploading notebooks**. Private Google Access reaches Google Cloud APIs (`*.googleapis.com`) only, whereas standalone cloud notebooks run Cell 2 `git sparse-checkout` against the public GitHub repository (`kc_ai_lab/` + lesson files) and **`28/35` (`80.0%`)** of workshop notebooks import extra workshop SDKs from PyPI. Setting `enable_network_pga = true` provisions Cloud Router (`kc-ai-pga-router-<region>`) and subnet-scoped Cloud NAT (`kc-ai-pga-nat-<region>`, `LIST_OF_SUBNETWORKS` -> `kc-ai-pga-subnet`, `ERRORS_ONLY` logging) at approximately ~\$0.044/hr while running with **zero external VM IPs** (\$0 after `terraform destroy`). `enable_network_pga` remains `default = false` in `infra/variables.tf` so default runs incur zero hourly NAT charges.
2. **Select the Private Subnet in the Runtime Dialog:** Choose VPC **`kc-ai-pga-vpc`** and subnet **`kc-ai-pga-subnet`** (in `var.region`, default `us-central1`), and leave **Enable public internet access** unchecked so runtimes launch with private IPs only (zero external VM IPs). Google Cloud API traffic (`*.googleapis.com`) traverses Private Google Access directly (\$0/month idle), and GitHub/PyPI egress uses the subnet-scoped Cloud NAT when `enable_network_pga = true`.
3. **Production Egress Hardening:** For production workloads, pair Cloud NAT with **Secure Web Proxy** or **Cloud NGFW** domain allowlists (`pypi.org`, `github.com`) and **VPC Service Controls**, and enable `enable_vpc_flow_logs = true` if VPC flow telemetry is required.
4. **Shared VPC / Pre-Existing Corporate Networks:** Set `create_notebook_network = false` (with `enable_network_pga = false`) if your organization already supplies a Shared VPC subnet; Terraform skips VPC/subnet creation and exports empty guarded network outputs cleanly.
5. **Non-Org Personal Project `default` VPC Hygiene:** On personal projects without `constraints/compute.skipDefaultNetworkCreation`, enabling `compute.googleapis.com` may auto-create GCP's legacy `default` VPC with permissive `0.0.0.0/0` SSH/RDP firewall rules. `kc-ai-pga-vpc` stays isolated (`auto_create_subnetworks = false`), and you can inspect or remove any unused `default` VPC rules with `gcloud compute firewall-rules list --filter="network:default"` and `gcloud compute networks delete default` once unused.

## Quickstart

Run all commands below from the workshop root (`workshops/knowledge-catalog-conversational-ai/`):

```bash
# 1. Authenticate Application Default Credentials and set the quota project
# Add --no-launch-browser when running over SSH / Cloudtop
gcloud auth application-default login
gcloud auth application-default set-quota-project <your-project-id>

# 2. Provision base infrastructure
cp infra/terraform.tfvars.example infra/terraform.tfvars
# Edit infra/terraform.tfvars and set project_id = "<your-project-id>"
# For BigQuery Studio / Colab Enterprise on vmExternalIpAccess projects,
# also set enable_network_pga = true before applying and uploading notebooks (~$0.044/hr Cloud NAT; $0 after destroy)
terraform -chdir=infra init
terraform -chdir=infra apply
terraform -chdir=infra output

# 3. Preview bootstrap & teardown safely offline
uv run python infra/bootstrap_knowledge_catalog.py --dry-run
uv run python infra/teardown_knowledge_catalog.py --dry-run

# 4. Live seed (4-vertical mesh, GCS SOPs, BigLake ObjectTable, Regional Model Armor template)
uv run python infra/bootstrap_knowledge_catalog.py

# 5. Deterministic reverse teardown
uv run python infra/teardown_knowledge_catalog.py --all
terraform -chdir=infra destroy
```

> [!NOTE]
> Updating your local clone with `git pull --ff-only` does not refresh notebooks already uploaded to BigQuery Studio. Re-upload or re-import updated `.ipynb` files into BigQuery Studio after pulling changes.

## Terraform Variables

All 27 variables in `infra/variables.tf` are listed below with their types, defaults, and validation rules.

| Variable | Type | Default | Purpose & Validation |
| :--- | :--- | :--- | :--- |
| `project_id` | `string` | *(required)* | Target Google Cloud project ID; rejects `"your-gcp-project-id"` and enforces `^[a-z][a-z0-9-]{4,28}[a-z0-9]$`. |
| `region` | `string` | `"us-central1"` | Regional location for the GCS bucket, Cloud DLP v2 template, and notebook networking. |
| `bq_location` | `string` | `"US"` | BigQuery multi-region or regional location for the `kc_ai_workshop` dataset. |
| `bq_dataset_id` | `string` | `"kc_ai_workshop"` | Project-owned BigQuery dataset holding the 4-vertical synthetic data mesh (7-day table TTL). |
| `bq_connection_id` | `string` | `"kc_ai_conn"` | BigQuery Cloud Resource connection ID for BigLake Object Tables and Vertex AI. |
| `workshop_bucket_name` | `string` | `""` | Optional GCS bucket name override; defaults to `<project_id>-kc-ai-workshop`. |
| `force_destroy_bucket` | `bool` | `true` | Allows `terraform destroy` to delete synthetic objects in the workshop GCS bucket. |
| `pubsub_topic_id` | `string` | `"kc-ai-metadata-feeds"` | Pub/Sub topic receiving Knowledge Catalog `metadataFeeds` signature-only notifications. |
| `dlp_deidentify_template_id` | `string` | `"kc-ai-workshop-dlp-deid"` | AIP-122 lowercase hyphenated ID for the regional Cloud DLP v2 de-identification template. |
| `create_safety_templates` | `bool` | `true` | Provisions the regional Cloud DLP v2 de-identification template (Model Armor uses the Python SDK). |
| `manage_shared_datasets` | `bool` | `true` | Manages the `kc_ai_workshop` BigQuery dataset in Terraform state. |
| `active_principal_member` | `string` | `""` | Optional IAM member (e.g., `user:you@example.com`) granted least-privilege workshop roles plus subnet-scoped `roles/compute.networkUser`. |
| `billing_account_id` | `string` | `""` | Optional Cloud Billing account ID used only when `enable_budget_alert = true`. |
| `monthly_budget_usd` | `number` | `50` | Optional monthly budget alert threshold in USD when `enable_budget_alert = true`. |
| `create_notebook_network` | `bool` | `true` | Provisions a \$0/month Private Google Access VPC and subnet by default for BigQuery Studio and Colab Enterprise. |
| `vpc_name` | `string` | `"kc-ai-pga-vpc"` | VPC name created when `create_notebook_network = true` or `enable_network_pga = true`. |
| `subnet_name` | `string` | `"kc-ai-pga-subnet"` | Private Google Access subnet name created when `create_notebook_network = true` or `enable_network_pga = true`. |
| `subnet_cidr` | `string` | `"10.42.0.0/24"` | RFC 1918 private IPv4 CIDR (`/16` to `/28`) for the Private Google Access notebook subnet; validated at `plan` time. |
| `labels` | `map(string)` | `{workshop = "knowledge-catalog-conversational-ai", managed_by = "terraform"}` | Resource labels applied across workshop infrastructure for FinOps attribution. |
| `enable_alloydb` | `bool` | `false` | Opt-in toggle to enable `alloydb.googleapis.com` (QueryData / dual-AlloyDB labs). |
| `enable_cloud_sql` | `bool` | `false` | Opt-in toggle to enable `sqladmin.googleapis.com` (QueryData PostgreSQL/MySQL labs). |
| `enable_spanner` | `bool` | `false` | Opt-in toggle to enable `spanner.googleapis.com` (QueryData GoogleSQL labs). |
| `enable_looker_bridge` | `bool` | `false` | Opt-in toggle to enable `looker.googleapis.com` (requires separate Looker Core license). |
| `enable_vertex_ai_search` | `bool` | `false` | Opt-in toggle to enable `dialogflow.googleapis.com` for optional Vertex AI Search / Discovery Engine flows. |
| `enable_budget_alert` | `bool` | `false` | Opt-in toggle to enable `billingbudgets.googleapis.com` and provision a Cloud Billing budget alert (requires `billing_account_id`). |
| `enable_vpc_flow_logs` | `bool` | `false` | Opt-in toggle to enable VPC Flow Logs on `kc-ai-pga-subnet` (off by default to avoid idle log ingestion charges). |
| `enable_network_pga` | `bool` | `false` | Opt-in toggle to provision Cloud Router and subnet-scoped Cloud NAT (~\$0.044/hr) for private outbound GitHub/PyPI egress without VM external IPs. |

## Terraform Outputs

Run `terraform -chdir=infra output` after `apply` to inspect all 10 exported values from `infra/outputs.tf`.

| Output | Description |
| :--- | :--- |
| `workshop_bucket_name` | Org-Policy-compliant GCS bucket holding synthetic SOPs and metadata job artifacts. |
| `bq_dataset_id` | Project-owned BigQuery dataset ID (7-day default table TTL). |
| `bq_connection_id` | BigQuery Cloud Resource connection name for BigLake Object Tables. |
| `bq_connection_service_account` | Google-managed service account attached to the BigQuery Cloud Resource connection. |
| `metadata_feeds_topic_id` | Pub/Sub topic ID for Knowledge Catalog `metadataFeeds` notifications. |
| `dlp_deidentify_template_name` | Regional Cloud DLP v2 de-identification template resource name (empty when `create_safety_templates = false`). |
| `notebook_vpc_name` | Private Google Access VPC name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled). |
| `notebook_subnet_name` | Private Google Access subnet name for BigQuery Studio / Colab Enterprise runtimes (empty when networking is disabled). |
| `notebook_subnet_id` | Resource ID of the Private Google Access notebook subnet (empty when networking is disabled). |
| `cloud_nat_enabled` | Boolean indicating whether opt-in Cloud Router and subnet-scoped Cloud NAT are provisioned on the notebook subnet. |

## Lifecycle CLI Flags

Both Python lifecycle CLIs run from the workshop root via `uv run python infra/<script>.py` and support offline dry-run inspection.

| Script | Flag | Default | Behavior |
| :--- | :--- | :--- | :--- |
| `infra/bootstrap_knowledge_catalog.py` | `--dry-run` | `false` | Validates configuration and prints planned actions without invoking GCP APIs. |
| `infra/bootstrap_knowledge_catalog.py` | `--skip-object-table` | `false` | Skips GCS SOP upload and BigLake Object Table creation (useful for fast BigQuery mesh re-seeding). |
| `infra/teardown_knowledge_catalog.py` | `--owner <tag>` | `infra_bootstrap` | Tears down active ledger resources created by a single owner tag. |
| `infra/teardown_knowledge_catalog.py` | `--all` | `false` | Tears down active resources across all owner tags recorded in `.kc_ai_lab_state.json`. |
| `infra/teardown_knowledge_catalog.py` | `--dry-run` | `false` | Lists tracked resources in reverse-dependency order without calling GCP delete APIs. |

## Enabled Google Cloud APIs

Every `google_project_service` resource in `infra/main.tf` sets `disable_on_destroy = false`, so `terraform -chdir=infra destroy` never disables shared project APIs.

<details>
<summary>View all 21 core APIs and 6 optional opt-in APIs</summary>

### Core Workshop APIs (21)

- `dataplex.googleapis.com`
- `datalineage.googleapis.com`
- `geminidataanalytics.googleapis.com`
- `cloudaicompanion.googleapis.com`
- `bigquery.googleapis.com`
- `bigquerystorage.googleapis.com`
- `bigqueryconnection.googleapis.com`
- `bigqueryunified.googleapis.com`
- `biglake.googleapis.com`
- `dataform.googleapis.com`
- `compute.googleapis.com`
- `storage.googleapis.com`
- `aiplatform.googleapis.com`
- `dlp.googleapis.com`
- `modelarmor.googleapis.com`
- `pubsub.googleapis.com`
- `discoveryengine.googleapis.com`
- `agentregistry.googleapis.com`
- `serviceusage.googleapis.com`
- `iam.googleapis.com`
- `cloudresourcemanager.googleapis.com`

### Optional Opt-In APIs (6, all disabled by default)

- `alloydb.googleapis.com` (`enable_alloydb = true`)
- `sqladmin.googleapis.com` (`enable_cloud_sql = true`)
- `spanner.googleapis.com` (`enable_spanner = true`)
- `looker.googleapis.com` (`enable_looker_bridge = true`)
- `dialogflow.googleapis.com` (`enable_vertex_ai_search = true`)
- `billingbudgets.googleapis.com` (`enable_budget_alert = true`)

</details>

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
