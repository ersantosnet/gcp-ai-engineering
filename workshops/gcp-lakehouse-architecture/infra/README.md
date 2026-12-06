# Cloud Infrastructure & Lifecycle Runbook (`workshops/gcp-lakehouse-architecture/infra/`)

This directory pairs **Org-Policy-compliant Terraform IaC** (core writable `us-central1` spine plus four default-off opt-in modules) with **idempotent Python bootstrap and teardown CLIs** for the **Google Cloud Lakehouse Architecture Workshop**:

1. **Core Terraform (`versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, `terraform.tfvars.example`)** — Enables the core Google Cloud APIs (`disable_on_destroy = false`), provisions a `us-central1` Cloud Storage bucket with Hierarchical Namespace (`hierarchical_namespace`), Uniform Bucket-Level Access (`uniform_bucket_level_access = true`), and enforced Public Access Prevention (`public_access_prevention = "enforced"`), creates `bronze/`, `silver/`, and `gold/` GCS Managed Folders, provisions four co-located `us-central1` BigQuery datasets (`lakehouse_workshop`, `lakehouse_bronze`, `lakehouse_silver`, `lakehouse_gold`), creates the `lakehouse_conn` Cloud Resource Connection with least-privilege IAM, creates the `google_biglake_iceberg_catalog` runtime catalog and default `medallion` namespace, and provisions the regional Cloud DLP v2 de-identification template (`lakehouse-workshop-dlp-deid`).
2. **Four Default-Off Opt-In Modules (`modules/*`)** — Every optional module defaults to `false` in `variables.tf` so baseline deployments incur zero idle networking, orchestration, or federation charges: `spark_network` (`enable_spark_network`), `org_hierarchy` (`enable_org_hierarchy`), `composer3` (`enable_composer3`), and `cross_cloud_federation` (`enable_cross_cloud_federation`).
3. **Python Lifecycle CLIs (`bootstrap_lakehouse.py`, `teardown_lakehouse.py`)** — Creates or verifies the regional Lakehouse Apache Iceberg REST catalog, Medallion namespaces (`medallion`, `bronze`, `silver`, `gold`), regional Knowledge Catalog entry group and aspect type, Cloud DLP v2 template, Regional Model Armor template (`modelarmor.us-central1.rep.googleapis.com`, leaving project-wide floor settings untouched), and optional SQL seeding, tracking created non-Terraform resources in `lakehouse_lab.ledger` for reverse-order teardown.

## Infrastructure Topology

```mermaid
flowchart LR
    subgraph CORE["Core Terraform (us-central1, Always On)"]
        APIS["Core Google Cloud APIs<br/>(disable_on_destroy = false)"]
        GCS["GCS HNS Bucket<br/>(UBLA + Enforced PAP)"]
        MF["GCS Managed Folders<br/>(bronze/, silver/, gold/)"]
        BQ["BigQuery Datasets<br/>(workshop, bronze, silver, gold)"]
        CONN["Cloud Resource Connection<br/>(lakehouse_conn + Least-Privilege IAM)"]
        CAT["Lakehouse Iceberg REST Catalog<br/>(google_biglake_iceberg_catalog)"]
        DLP["Regional Cloud DLP v2 Template<br/>(lakehouse-workshop-dlp-deid)"]
    end

    subgraph OPT["Opt-In Modules (default = false)"]
        NET["spark_network<br/>(PGA VPC, NAT, SWP Subnet)"]
        ORG["org_hierarchy<br/>(Folders, Custom Constraints, PAM, VPC-SC Dry-Run)"]
        CMP["composer3<br/>(Managed Airflow 2.11 / 3.x)"]
        FED["cross_cloud_federation<br/>(Regional Secret, Keyless WIF, Federated Catalog)"]
    end

    subgraph PY["Python Bootstrap & Ledger CLI"]
        BOOT["bootstrap_lakehouse.py<br/>(REST Namespaces, KC, DLP, Model Armor)"]
        MA["Regional Model Armor Template<br/>(modelarmor.us-central1.rep.googleapis.com)"]
        LED["Locked Resource Ledger<br/>(.lakehouse_lab_state.json)"]
        TD["teardown_lakehouse.py<br/>(Reverse-Order Cleanup)"]
    end

    APIS --> GCS
    APIS --> BQ
    APIS --> CONN
    APIS --> CAT
    APIS --> DLP
    GCS --> MF
    GCS --> CAT
    BOOT --> CAT
    BOOT --> MA
    BOOT --> LED
    TD --> LED
    CORE -.-> OPT
```

## Dual-Location & Org-Policy Guardrails

All writable resources stay co-located in `us-central1`, while zero-setup read-only Borderless Lakehouse public datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) reside in the `US` multi-region.

| Control | Implementation | Operational Rationale |
| :--- | :--- | :--- |
| **User ADC Quota Billing** | `user_project_override = true` and `billing_project = var.project_id` on `google` and `google-beta` providers | Routes BigLake, Knowledge Catalog, Data Lineage, Cloud DLP v2, and Model Armor quota billing to the active project under user ADC. |
| **Zero Static Credentials** | Zero static service account key resources across Terraform and Python | Complies with `iam.disableServiceAccountKeyCreation`; uses ADC, Google-managed connection identities, credential vending, and Workload Identity Federation. |
| **Storage Hardening & HNS** | `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, `hierarchical_namespace { enabled = true }` | Complies with `storage.uniformBucketLevelAccess` and `storage.publicAccessPrevention` while enabling atomic directory renames and GCS Managed Folders. |
| **Safe Shared-Project Destroy** | `disable_on_destroy = false` and `disable_dependent_services = false` on every `google_project_service` | Prevents `terraform destroy` from disabling APIs used by sibling workloads or workshops in a shared project. |
| **Regional Model Armor Isolation** | Cloud DLP v2 in Terraform; Regional Model Armor (`lakehouse-workshop-ma-guard`) via `bootstrap_lakehouse.py` against `modelarmor.us-central1.rep.googleapis.com` | Keeps Model Armor lifecycle tracked in `lakehouse_lab.ledger` and **never** creates or modifies project-wide Model Armor floor settings. |
| **Keyless Borderless Secret Parity** | `google_secret_manager_regional_secret` in `var.region` (`us-central1`) with no version payload in state | Co-locates secrets with federated catalog `primary_location` and keeps external credentials out of Terraform state. |
| **Zero Idle Opt-In Spend** | `enable_spark_network`, `enable_org_hierarchy`, `enable_composer3`, and `enable_cross_cloud_federation` all default to `false` | Avoids idle Cloud NAT, Composer 3, or organization-level side effects unless explicitly opted in. |

## Opt-In Terraform Modules

Each module under `modules/` is gated by a boolean flag defaulting to `false` in root `variables.tf`:

| Module Directory | Root Flag (`default = false`) | Primary Resources | Workshop Lessons |
| :--- | :--- | :--- | :--- |
| `modules/spark_network/` | `enable_spark_network` | Custom VPC, Private Google Access subnet, shuffle firewall, Cloud Router, Cloud NAT, optional Secure Web Proxy proxy-only subnet | Module `02`, Module `05` |
| `modules/org_hierarchy/` | `enable_org_hierarchy` | Optional root/storage/compute folders and split projects, custom Org Policy constraints (`analyticshub`, `dataplex`, `datalineage`), PAM JIT entitlement, VPC-SC Dry-Run access policy and perimeter | Module `02`, Module `03`, Module `04` |
| `modules/composer3/` | `enable_composer3` | Dedicated worker SA, Cloud Composer 3 environment (Airflow `2.11.1` default or Airflow `3.x` override, Private IP, automatic Data Lineage integration) | Module `06` |
| `modules/cross_cloud_federation/` | `enable_cross_cloud_federation` | Regional Secret Manager container, Workload Identity Federation pool, optional OIDC and AWS providers, keyless reader SA, optional `CATALOG_TYPE_FEDERATED` skeleton | Module `07` |

## Step 1 — Provision Core Infrastructure with Terraform

1. Copy the sanitized variable template to a local gitignored `terraform.tfvars` file:

   ```bash
   cp workshops/gcp-lakehouse-architecture/infra/terraform.tfvars.example \
      workshops/gcp-lakehouse-architecture/infra/terraform.tfvars
   ```

2. Replace `my-project-id` in `terraform.tfvars` with your Google Cloud project ID.
3. Format, initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/gcp-lakehouse-architecture/infra fmt -check -recursive
   terraform -chdir=workshops/gcp-lakehouse-architecture/infra init
   terraform -chdir=workshops/gcp-lakehouse-architecture/infra validate
   terraform -chdir=workshops/gcp-lakehouse-architecture/infra apply
   ```

## Step 2 — Bootstrap Regional Catalog, Knowledge Catalog & Safety Templates

Preview the plan offline with zero network calls or ledger mutations first, then run live:

```bash
# Offline preview (exits 0, outputs JSON with "dry_run": true, zero ledger writes)
workshops/gcp-lakehouse-architecture/.venv/bin/python \
  workshops/gcp-lakehouse-architecture/infra/bootstrap_lakehouse.py --dry-run

# Live bootstrap against us-central1 (records created resources in .lakehouse_lab_state.json)
workshops/gcp-lakehouse-architecture/.venv/bin/python \
  workshops/gcp-lakehouse-architecture/infra/bootstrap_lakehouse.py \
  --project my-project-id \
  --region us-central1 \
  --owner-tag bootstrap
```

## Step 3 — Reverse-Order Teardown & Destroy

Clean up ledger-tracked resources first, confirm `remaining_active: 0`, and then destroy Terraform-managed resources:

```bash
# Offline preview (zero cloud deletion, zero ledger mutation)
workshops/gcp-lakehouse-architecture/.venv/bin/python \
  workshops/gcp-lakehouse-architecture/infra/teardown_lakehouse.py --dry-run

# Full reverse-order ledger teardown
workshops/gcp-lakehouse-architecture/.venv/bin/python \
  workshops/gcp-lakehouse-architecture/infra/teardown_lakehouse.py \
  --project my-project-id \
  --region us-central1 \
  --all

# Remove Terraform-managed bucket, managed folders, datasets, connection, catalog, and DLP template
terraform -chdir=workshops/gcp-lakehouse-architecture/infra destroy
```

## Official Documentation References

- [Lakehouse Terraform Support](https://docs.cloud.google.com/lakehouse/docs/terraform-support)
- [Lakehouse Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Cloud Storage Hierarchical Namespace](https://docs.cloud.google.com/storage/docs/hns-overview)
- [Cloud Storage Managed Folders](https://docs.cloud.google.com/storage/docs/managed-folders)
- [Cloud DLP De-Identification Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
