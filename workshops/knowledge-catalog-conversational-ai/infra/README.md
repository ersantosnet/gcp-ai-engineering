# Workshop Infrastructure (`infra/`)

Org-Policy-compliant Terraform configuration and Python lifecycle CLIs for **Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents**.

## Safety & Org-Policy Invariants

- **Quota-Project Billing:** Both `google` and `google-beta` providers set `user_project_override = true` and `billing_project = var.project_id`.
- **Shared API Safety:** Every `google_project_service` sets `disable_on_destroy = false` so `terraform destroy` never disables active APIs in shared projects.
- **Zero Static Keys:** Uses caller ADC and Google-managed BigQuery Cloud Resource connections (`kc_ai_conn`); zero `google_service_account_key` resources.
- **Locked Storage:** GCS bucket enforces `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and a 14-day delete lifecycle for temporary prefixes.
- **7-Day Dataset TTL:** `kc_ai_workshop` sets `default_table_expiration_ms = 604800000` (7 days).
- **DLP vs. Model Armor Split:** Regional Cloud DLP v2 (`kc-ai-workshop-dlp-deid`) lives in Terraform. Regional Model Armor (`kc-ai-workshop-ma-guard`) is provisioned via the Python SDK (`modelarmor.<region>.rep.googleapis.com`) inside `bootstrap_knowledge_catalog.py`, tracked in `kc_ai_lab.ledger`, and deleted cleanly by `teardown_knowledge_catalog.py`. Project-wide Model Armor floor settings are never modified.
- **Default-Off Optional Flags:** `enable_alloydb`, `enable_cloud_sql`, `enable_spanner`, `enable_looker_bridge`, `enable_vertex_ai_search`, `enable_budget_alert`, and `enable_network_pga` all default to `false`.

## Quickstart

```bash
# 1. Provision base infrastructure
cp terraform.tfvars.example terraform.tfvars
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
