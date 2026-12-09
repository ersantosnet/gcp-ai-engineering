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

```bash
# 1. Provision base infrastructure
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars and set project_id = "<your-project-id>"
# For BigQuery Studio / Colab Enterprise on vmExternalIpAccess projects,
# also set enable_network_pga = true before applying and uploading notebooks (~$0.044/hr Cloud NAT; $0 after destroy)
terraform init
terraform apply

# 2. Preview bootstrap & teardown safely offline
uv run python infra/bootstrap_knowledge_catalog.py --dry-run
uv run python infra/teardown_knowledge_catalog.py --dry-run

# 3. Live seed (4-vertical mesh, GCS SOPs, BigLake ObjectTable, Regional Model Armor template)
uv run python infra/bootstrap_knowledge_catalog.py

# 4. Deterministic reverse teardown
uv run python infra/teardown_knowledge_catalog.py --all
terraform destroy
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
