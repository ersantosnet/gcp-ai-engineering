# Module 02 — Resource Hierarchy, IAM, FinOps & Zero-Trust

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 02](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [ADR 02](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) · [Official References](../references/README.md)

Enterprise Lakehouse security and cost governance begin before the first Parquet or Apache Iceberg table is written. Module `02` designs the full control plane wrapping your `us-central1` writable Lakehouse spine: Organization-to-Project blast-radius isolation, Compute-vs.-Storage project separation, Zero-Trust human and AI agent identities, VPC Service Controls (`VPC-SC`), Cloud KMS encryption and GDPR crypto-shredding, Security Lakehouse log analytics, `FOCUS` FinOps chargeback, and Lakehouse Managed Disaster Recovery (`DR`).

## Module Architecture Flow

```mermaid
flowchart TB
    subgraph Org["02.1 Resource Hierarchy & Private Networking"]
        F["Org -> Folders -> Split Storage & Compute Projects"]
        NET["Shared VPC · Private Service Connect · Secure Web Proxy"]
    end

    subgraph Identity["02.2 Zero-Trust Identity & Credential Vending"]
        IAM["IAM Allow/Deny · UAP · PAM JIT · Policy Simulator & Analyzer"]
        AG["IAM Agent Identity (SPIFFE / 3LO / PAB) · CAA (mTLS + DPoP) · IAP for Agents"]
        CV["Iceberg REST Catalog/Namespace/Table ACLs (etag) · Credential Vending"]
    end

    subgraph Perimeter["02.3 Perimeter, Cryptography & Security Lakehouse"]
        VPCSC["VPC-SC Dry-Run -> Enforced · KMS Autokey · Cloud EKM + KAJ"]
        SEC["Secret Manager Regional/Backup · AEAD Crypto-Shredding · Audit Manager"]
        SIEM["SCC DSPM · Log Analytics (_AllLogs) · Google SecOps (udm_events) · CAI"]
    end

    subgraph FinOps["02.4 FinOps, App Hub & Managed DR"]
        FIN["BQ Editions & Slots · FOCUS Billing Export · FinOps Hub · Pub/Sub Breakers"]
        DR["App Hub Service Topology · Managed DR (Soft vs. Hard Failover)"]
    end

    Org --> Identity --> Perimeter --> FinOps
```

## Lesson Index

Every lesson pairs an intuition-first `README.md`, a five-badge `demo.ipynb`, offline-verifiable Python scripts (`demo.py`, `exercise.py`, `solution.py`), and dry-run-validated GoogleSQL artifacts (`demo.sql`, `exercise.sql`, `solution.sql`).

| Lesson | Topic | Exec Tag | Break-It Lab | Companion Terraform / Runtime |
| :--- | :--- | :---: | :---: | :--- |
| [**02.1**](02.1_org_hierarchy_compute_storage_split_and_multi_tenancy/README.md) | Organization Hierarchy, Compute-vs.-Storage Split, Private Networking & Multi-Tenancy | `LIVE-OPT-IN` | — | [`org_hierarchy`](../infra/modules/org_hierarchy/main.tf) · [`spark_network`](../infra/modules/spark_network/main.tf) |
| [**02.2**](02.2_iam_uap_agent_identity_caa_iap_vending_and_pam/README.md) | IAM Allow/Deny, UAP, Agent Identity, CAA, IAP for Agents, Credential Vending & PAM | `LIVE-CORE` | **Break-It `#3`** | `lakehouse_lab.catalog_ops` · `lakehouse_lab.sql_runner` |
| [**02.3**](02.3_vpc_sc_kms_autokey_ekm_secrets_gdpr_and_security_lakehouse/README.md) | VPC-SC, Cloud KMS Autokey & EKM, Secret Manager, GDPR Crypto-Shredding & Security Lakehouse | `LIVE-OPT-IN` | **Break-It `#4a`** | [`org_hierarchy`](../infra/modules/org_hierarchy/main.tf) · `lakehouse_lab.sanitizer` |
| [**02.4**](02.4_bigquery_editions_focus_finops_app_hub_and_managed_dr/README.md) | BigQuery Editions, `FOCUS` FinOps, App Hub & Lakehouse Managed DR | `LIVE-CORE` | **Break-It `#4b`** | `lakehouse_lab.medallion_model` · `lakehouse_lab.pricing` |

## Companion Hubs & Math Bridges

- **Textbook Chapter:** [Lecture 02 — Resource Hierarchy, IAM, FinOps & Zero-Trust](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md)
- **Architecture Decision Record:** [ADR 02 — Hierarchy, Agent Identity, VPC-SC & Managed DR](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md)
- **Foundational Math Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Probability and Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb)
- **Quick-Reference Companion:** `cheatsheets/02_iam_agent_identity_vpc_sc_and_security_checklist.md` and `slides/01_foundations_storage_security_and_finops_deck.md`

## Execution Tags & Safety Guardrails

1. **`LIVE-CORE` (`02.2`, `02.4`):** Execute against your single-project `us-central1` workshop setup without organization-level admin privileges. Every script enforces `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) and `x-goog-user-project` caller billing.
2. **`LIVE-OPT-IN` (`02.1`, `02.3`):** Run real local and offline contract validators by default and print explicit prerequisite notices for Organization-level folders, VPC-SC perimeters, or KMS Autokey/EKM changes managed under `infra/modules/org_hierarchy/` (`enable_org_hierarchy = false`) and `infra/modules/spark_network/` (`enable_spark_network = false`).
3. **Zero Static Keys:** All designs use Workload Identity Federation (`WIF`), IAM Agent Identity (`SPIFFE` X.509 certificates), short-lived Credential Vending tokens, and PAM Just-in-Time (`JIT`) grants.

## Quick Verification Commands

```bash
# Preview offline execution plans for all four lessons (\$0, zero GCP credentials)
for script in 02_resource_hierarchy_iam_finops_and_zero_trust/*/demo.py; do
  .venv/bin/python -B "$script" --print-plan
done

# Run free static SQL validation across Module 02
../../tools/.venv/bin/python -B ../../tools/bq_dry_run.py 02_resource_hierarchy_iam_finops_and_zero_trust/*/*.sql
```

## Official Documentation

| Topic | Official Google Cloud Documentation |
| :--- | :--- |
| Lakehouse Terraform Support | [Terraform support for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/terraform-support) |
| Lakehouse Authentication | [Authenticate to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/authentication) |
| Lakehouse IAM & Access Control | [IAM and access control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) |
| Lakehouse IAM Roles | [Lakehouse IAM roles and permissions](https://docs.cloud.google.com/lakehouse/docs/iam-roles) |
| Credential Vending Overview | [About credential vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) |
| Enable Credential Vending | [Enable credential vending](https://docs.cloud.google.com/lakehouse/docs/enable-credential-vending) |
| Catalog, Namespace & Table ACLs | [Manage table access control lists](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl) |
| Lakehouse Cloud Audit Logs | [View Lakehouse audit logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs) |
| Managed Disaster Recovery Overview | [About managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) |
| Configure Managed Disaster Recovery | [Use managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
