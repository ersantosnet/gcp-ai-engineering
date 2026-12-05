# Cloud Infrastructure & Lifecycle Runbook (`workshops/bigquery-ai-ml-bigframes/infra/`)

This directory pairs **Org-Policy-compliant Terraform IaC** with **idempotent Python bootstrap and teardown CLIs** for the **BigQuery AI, Machine Learning & Unstructured Data Workshop**:

1. **Declarative Terraform (`versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, `terraform.tfvars.example`)** — Enables required Google Cloud APIs (`disable_on_destroy = false`), provisions a Uniform Bucket-Level Access GCS bucket with Public Access Prevention enforced, creates the `bq_ai_workshop` BigQuery dataset (`manage_shared_datasets`), creates the `bq_ai_conn` Cloud Resource Connection with least-privilege IAM, provisions the regional Cloud DLP v2 de-identification template (`bq-ai-workshop-dlp-deid`), and offers an opt-in Private Google Access Spark VPC + Cloud NAT (`enable_spark_network = false`).
2. **Python Lifecycle CLIs (`bootstrap_bigquery_ai.py`, `teardown_bigquery_ai.py`)** — Generates deterministic multi-industry multimodal fixtures, uploads them to Cloud Storage, runs `data/seed_bigquery_tables.sql`, idempotently ensures the Regional Model Armor template (`bq-ai-workshop-ma-guard`) via the Python SDK without touching project floor settings, tracks every resource in `bq_ai_lab.ledger`, and tears everything down cleanly in reverse order.

## Infrastructure Topology

```mermaid
flowchart LR
    subgraph TF["Terraform IaC (Org-Policy Compliant)"]
        APIS["17 Core Google Cloud APIs<br/>(disable_on_destroy = false)"]
        GCS["GCS Bucket<br/>(UBLA + Public Access Prevention)"]
        BQDS["BigQuery Dataset<br/>(bq_ai_workshop in US)"]
        CONN["Cloud Resource Connection<br/>(bq_ai_conn + Least-Privilege IAM)"]
        DLP["Regional Cloud DLP v2 Template<br/>(bq-ai-workshop-dlp-deid)"]
        VPC["Optional PGA VPC + Cloud NAT<br/>(enable_spark_network = false)"]
    end

    subgraph PY["Python Bootstrap & Ledger CLI"]
        GEN["Pure-Python Fixture Generator<br/>(PDFs, PNGs, WAV, Multi-Industry CSVs)"]
        SQL["Idempotent SQL Seeder<br/>(data/seed_bigquery_tables.sql)"]
        MA["Regional Model Armor Template<br/>(bq-ai-workshop-ma-guard via REP SDK)"]
        LED["Process-Safe Resource Ledger<br/>(.bq_ai_lab_state.json)"]
    end

    APIS --> GCS
    APIS --> BQDS
    APIS --> CONN
    APIS --> DLP
    GEN --> GCS
    SQL --> BQDS
    CONN --> BQDS
    GEN --> LED
    SQL --> LED
    MA --> LED
```

## Org-Policy & Security Guardrails

| Control | Implementation | Operational Rationale |
| :--- | :--- | :--- |
| **User ADC Quota Billing** | `user_project_override = true` and `billing_project = var.project_id` on both `google` and `google-beta` providers | Ensures Cloud DLP v2, Regional Model Armor, and Dataplex calls bill the active project under user Application Default Credentials. |
| **Zero Static SA Keys** | Zero `google_service_account_key` resources anywhere in Terraform or Python | Complies with `iam.disableServiceAccountKeyCreation`; uses ADC and Google-managed BigQuery connection identities. |
| **Storage Hardening** | `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"` | Complies with `storage.uniformBucketLevelAccess` and `storage.publicAccessPrevention` Org Policies. |
| **Document AI First-Run vs. Steady-State IAM** | Connection SA receives `roles/documentai.editor` for first-run `bq-created-layout-parser` creation | Downgrade to `roles/documentai.viewer` in steady-state production once the managed layout parser processor exists. |
| **Cloud AI & Translation IAM Scope** | Connection SA receives `roles/cloudtranslate.user` and `roles/serviceusage.serviceUsageConsumer` | Required for Lesson `02.4` Cloud AI remote models (`ML.TRANSLATE` over `CLOUD_AI_TRANSLATE_V3`, Vision, NLP) so the connection SA can consume project APIs; scalar `AI.TRANSLATE` runs under end-user credentials without a connection. |
| **Regional Safety Split** | Cloud DLP v2 template (`bq-ai-workshop-dlp-deid`) in Terraform; Regional Model Armor (`bq-ai-workshop-ma-guard`) in `bootstrap_bigquery_ai.py` via `modelarmor.<region>.rep.googleapis.com` | Keeps Model Armor lifecycle scoped to `bq_ai_lab.ledger` and **never** modifies project-wide Model Armor floor settings. |
| **Zero Idle NAT Spend** | `enable_spark_network = false` by default | Avoids always-on Cloud NAT hourly charges unless explicitly enabled for Spark stored procedure networking labs. |

## Step 1 — Provision Cloud Infrastructure with Terraform

1. Copy the sanitized template to a local gitignored `terraform.tfvars` file:

   ```bash
   cp workshops/bigquery-ai-ml-bigframes/infra/terraform.tfvars.example \
      workshops/bigquery-ai-ml-bigframes/infra/terraform.tfvars
   ```

2. Replace `my-project-id` in `terraform.tfvars` with your Google Cloud project ID.
3. Validate formatting, initialize providers, and apply:

   ```bash
   terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra fmt -check
   terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra init
   terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra validate
   terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra apply
   ```

## Step 2 — Seed Multimodal Fixtures, BigQuery Tables & Regional Model Armor

Preview the bootstrap plan offline with zero cloud mutations first, then run live against your configured project:

```bash
# Offline preview (zero network calls, zero ledger writes)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/infra/bootstrap_bigquery_ai.py --dry-run

# Live bootstrap (uploads multimodal fixtures, executes seed SQL, ensures Model Armor template)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/infra/bootstrap_bigquery_ai.py \
  --project my-project-id \
  --owner-tag bootstrap
```

## Step 3 — Deterministic Teardown & Verification

Every created GCS object prefix, BigQuery table/view, and Regional Model Armor template is recorded in `.bq_ai_lab_state.json`. Clean up resources in reverse order and confirm `remaining_active: 0`:

```bash
# Preview teardown without mutating cloud state
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run

# Owner-scoped or full ledger teardown
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py \
  --project my-project-id \
  --all

# Optional: remove Terraform-managed bucket, dataset, connection, and DLP template
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra destroy
```

## Official Documentation References

- [Create a BigQuery Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection)
- [BigQuery Object Tables & ObjectRef Overview](https://docs.cloud.google.com/bigquery/docs/object-table-introduction)
- [Cloud DLP De-Identification Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [Model Armor Templates & Regional Endpoints](https://docs.cloud.google.com/model-armor/overview)
- [Terraform Google Provider Configuration (`user_project_override`)](https://registry.terraform.io/providers/hashicorp/google/latest/docs/guides/provider_reference)
