# ADR 03: Four-Way Medallion Topology, Certified Data Products, Differential Privacy Clean Rooms, and Confidential Space

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (Reference Standard for Module `03`)
**Scope:** Medallion Tiering (`us-central1` writable spine), Knowledge Catalog Logical Mesh & `ApprovalWorkflowService`, Authorized Access Scaling, and Cross-Organization Zero-Copy Sharing
**Navigation:** [Architectures Hub](./README.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [Lecture 03](../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [Module 03](../03_medallion_architecture_physical_logical_and_hybrid/README.md) · [Official References](../references/README.md)

## Context and Problem Statement

Enterprise Google Cloud Lakehouse teams routinely encounter four architectural failures when implementing Medallion pipelines and multi-party sharing:

1. **The 3x Medallion Hop Tax:** Copying every table physically across Bronze, Silver, and Gold amplifies a `10 TiB` Bronze workload at `5%` daily churn to `37.0 TiB` (`3.70x` under our deterministic analytical model) once 7-day Time Travel retention accrues on derived tiers, tripling ETL compute and delaying freshness SLAs.
2. **ACL and Metadata Lifecycle Fragility:** Exposing thousands of per-tenant views directly as Authorized Views hits BigQuery's **`2,500`-resource dataset ACL ceiling**, while routine redeployments (`CREATE OR REPLACE`) expire Authorized Routine grants, destructive `AspectType` edits fail immutability checks, and Preview `DataDomainBinding` entries persist after IAM revocation.
3. **Ungoverned Self-Service Sprawl:** Ad-hoc dataset IAM tickets lack business contracts, refresh SLAs, approver separation of duties, and expiration hygiene.
4. **Cross-Organization Side-Channel Exposure:** Sharing a single multi-tenant table across untrusted organizations via Row-Level Security (`CREATE ROW ACCESS POLICY`) exposes records to differencing, timing, and error-oracle attacks, while raw Analytics Hub exchanges without organization policy constraints risk accidental public listing publication.

## Decision

Adopt the **Hybrid Enterprise Medallion** as the default Google Cloud Lakehouse architecture, reserving Pure Physical, Copy-on-Write, and Pure Logical boundaries strictly for workloads matching their technical triggers, and mandate **Analytics Hub Custom Org Constraints + Differential Privacy Data Clean Rooms (SQL) or Confidential Space TEEs (arbitrary compute/ML)** at every cross-organization trust boundary.

### Architectural Pillars

1. **Physical Immutable Bronze (`us-central1`):** Land raw source payloads in Cloud Storage buckets protected by **Uniform Bucket-Level Access (UBLA)**, **Managed Folders** (`bronze/`, `silver/`, `gold/`), and **Bucket Lock (WORM)** where regulatory immutability is required. Place high-churn BigQuery Bronze datasets (`lakehouse_bronze`) on **`LOGICAL` storage billing** to avoid physical Time Travel/Fail-Safe inflation.
2. **Copy-on-Write Dev/QA & Atomic Publishing:** Use BigQuery `CREATE TABLE CLONE` for writable QA sandboxes, `CREATE SNAPSHOT TABLE` for immutable retention beyond 7 days, and **Apache Iceberg Write-Audit-Publish (WAP)** branches for atomic batch promotion. Enforce a mandatory post-publish branch-cleanup step so Lakehouse automatic table management (`gcp.biglake.table-management.enabled = 'true'`) resumes background snapshot expiration (GC is skipped while any branch or tag exists).
3. **Pure Logical Silver & Scaled Authorized Access:** Organize assets logically with **Knowledge Catalog `DataDomain` and lifecycle Subdomains** (`raw`, `curated`, `published`), additive-only **`AspectTypes`** (`product_tier`, `data_stage`, SLA, PII, `dataplex-types.global.contacts`), and **Data Governance Tags** (`purpose=DATA_GOVERNANCE`, `1` per column, `<= 1,000` unique per table). Consolidate multi-view access behind **Authorized Datasets** (1 ACL slot bypassing the `2,500`-resource ceiling) and reserve **Authorized Routines** for tightly governed TVFs with scripted ACL refresh after `CREATE OR REPLACE`. Restrict **Row-Level Security** (`FILTER USING`, system-managed `roles/bigquery.filteredDataViewer`) strictly to **single-organization** tenants.
4. **Materialized Certified Gold `DataProducts`:** Materialize high-fanout Gold tables (Kimball Star Schema, One Big Table, or `RANGE<DATE>` SCD2) using `PHYSICAL` storage billing when compression beats retention-adjusted break-even. Package curated assets into **Knowledge Catalog `DataProducts`** (`<= 50` same-location `DataAssets`, `<= 3` `AccessGroups`) and enforce self-service access and metadata approvals via **`ApprovalWorkflowService` `changeRequests`** (`<= 250` ops/batch, idempotent replay without transactional rollback, `90`-day TTL).
5. **Cross-Organization Zero-Copy & Privacy-Preserving Sharing:** Enforce **Analytics Hub Custom Org Policy CEL Constraints** denying `DISCOVERY_TYPE_PUBLIC` on `DataExchange` and `Listing`, mandating subscriber email audit logging (`logLinkedDatasetQueryUserEmail == true`), and requiring Data Clean Room exchanges for sensitive partner datasets. Apply **`WITH DIFFERENTIAL_PRIVACY`** with explicit clamping (`contribution_bounds_per_group` / `contribution_bounds_per_row`), `max_groups_contributed`, `join_restriction_policy`, and cumulative `epsilon_budget`/`delta_budget` on Clean Room views. Route multi-party ML and custom non-SQL workloads to **Confidential Space** (AMD SEV / Intel TDX / NVIDIA Confidential Computing) gated by Workload Identity Pool remote attestation.

## Reference System Topology

```mermaid
flowchart TB
    subgraph Landing["Bronze Layer - Physical & WORM (us-central1)"]
        GCS["GCS HNS + UBLA Bucket<br/>Managed Folders + Bucket Lock WORM"]
        BQB["lakehouse_bronze<br/>(BQ LOGICAL Billing)"]
        WAP["Iceberg REST Catalog<br/>WAP Audit Branch -> Drop Post-Publish"]
    end

    subgraph Curated["Silver Layer - Logical Mesh & CoW"]
        KC["Knowledge Catalog<br/>DataDomains + Subdomains + AspectTypes"]
        AD["Authorized Dataset<br/>(1 Source ACL Slot, Bypasses 2,500 Cap)"]
        CLN["BQ Table Clones & Snapshots<br/>(Delta-Only Storage)"]
        SCD["Temporal RANGE SCD2 / Data Vault 2.0"]
    end

    subgraph Serving["Gold Layer - Certified Hybrid DataProducts"]
        DP["Knowledge Catalog DataProduct<br/>(<= 50 Assets, <= 3 AccessGroups)"]
        AW["ApprovalWorkflowService<br/>(changeRequests: <= 250 ops, 90d TTL)"]
        MOD["Star Schema / OBT<br/>(BQ PHYSICAL Billing)"]
    end

    subgraph External["Cross-Organization Trust Boundary"]
        CEL["Org Policy CEL Constraints<br/>(Deny PUBLIC, Require DCR & Audit Log)"]
        AH["Analytics Hub Linked Datasets<br/>& Pub/Sub Stream Sharing"]
        DCR["Data Clean Room View<br/>(WITH DIFFERENTIAL_PRIVACY + epsilon_budget)"]
        CS["Confidential Space TEE<br/>(AMD SEV / Intel TDX + WIF Attestation)"]
    end

    GCS --> BQB
    GCS --> WAP
    BQB --> AD
    WAP --> AD
    BQB -.-> CLN
    AD --> SCD
    KC -.-> BQB
    KC -.-> AD
    KC -.-> DP
    SCD --> MOD
    MOD --> DP
    AW --> DP
    CEL -.-> AH
    CEL -.-> DCR
    DP --> AH
    DP --> DCR
    GCS --> CS
```

## Rejected Alternatives and Trade-Offs

| Rejected Alternative | Why Rejected | Condition Where Alternative Re-Applies |
| :--- | :--- | :--- |
| **Uniform Pure Physical 3-Hop Medallion** | Amplifies storage to `3.70x` (`10 TiB` -> `37.0 TiB` at 5% daily churn, 30d retention in deterministic model), multiplies ETL slot spend, and adds batch hop latency across every dataset. | Datasets mandated by auditors to maintain physically segregated KMS/EKM keys, separate VPC-SC perimeters, or WORM retention at every tier. |
| **Uniform Pure Logical (Zero Gold Materialization)** | Minimizes storage (`1.00x`), but forces hundreds of concurrent BI queries and AI agents to recompute expensive multi-way Silver/Gold joins and deduplication window functions on every read. | Low-concurrency exploratory datasets or ephemeral staging projections where query cost is negligible relative to storage. |
| **Per-Tenant Authorized Views on Source Dataset** | Hard-fails at BigQuery's `2,500` authorized-resource ACL ceiling per dataset and requires source `datasets.setIamPolicy` privileges for every view deployment. | Fewer than ~50 stable views where an Authorized Dataset's future-view inheritance is unacceptable to security reviewers. |
| **Cross-Organization Row-Level Security** | Vulnerable to differencing, error-oracle, and timing side channels when external organizations execute arbitrary SQL. | Single-organization departmental tenancy where IAM, audit logging, and insider-threat controls share one trust boundary. |
| **Unbounded SQL Views in Data Clean Rooms (Implicit Clamping Only)** | Implicit clamping consumes query `epsilon` budget, degrades accuracy on small groups, and fails to cap cumulative linkage without `epsilon_budget`/`delta_budget`. | Synthetic or public reference tables containing no protected privacy unit. |

## Capacity Limits, Quotas, and Lifecycle Guardrails

| Component | Enforced Limit / Default | Required Operational Control |
| :--- | :--- | :--- |
| **BigQuery Dataset ACL** | `2,500` total authorized resources (views + routines + datasets) | Group views inside an Authorized Dataset; restrict `tables.create`/`update` to CI/CD deployer |
| **Authorized Routine Lifecycle** | `CREATE OR REPLACE` / `routines.update` expires authorization; stale ACL clears within `24h` | Run automated stale-entry removal + re-authorization step inside deployment pipeline |
| **Iceberg Auto Table Management** | Snapshot age default `5d` (rec. max `7d`), min keep `1`, `256 MB` coalesce (`zstd`/`snappy`), skipped if **any** branch/tag exists | Drop WAP audit branches immediately after fast-forward; audit orphan files separately |
| **Data Governance Tags** | `1` tag per column, up to `1,000` unique tags per table | Standardize enterprise sensitivity taxonomy before binding masking policies |
| **`DataDomainBinding` (Preview)** | IAM verified only at creation; revoking IAM does **not** unbind | Execute explicit `bindings.delete` in offboarding runbooks |
| **`AspectType` Schema** | Additive changes only after creation | Version breaking schemas (`-v2`) with dual-read transition window |
| **Knowledge Catalog `DataProduct`** | Max `50` `DataAssets` (same location); max `3` `AccessGroups` | Partition broad domains into cohesive bounded-context data products |
| **`ApprovalWorkflowService`** | Max `250` ops per `requestBatchMetadataChange`; **no transactional rollback**; `90`-day `NEW` TTL | Chunk batches to `<= 250`, make ops idempotent, alert on `NEW` requests older than `60` days |
| **DP Clean Room Policy** | `max_epsilon_per_query` & `epsilon_budget`: `0.001`–`1e+15`; `delta_per_query`: `1e-15`–`1`; `delta_budget`: `1e-15`–`1000` | Set explicit clamping bounds, monitor remaining budget, require contributor approval to bump budget |
| **Analytics Hub Custom Constraints** | Checked on `CREATE`/`UPDATE` only; dry-run skips existing DCR listings; lowercase `replicaLocations` | Pair preventive org policies with periodic Cloud Asset Inventory audit sweeps |

## IAM, VPC Service Controls, and 7-Dimension Spine Alignment

- **Separation of Duties:** Separate Bronze ingestion writers, Silver CI/CD view owners, Knowledge Catalog approvers (`roles/dataplex.workflowApprover`), workflow admins (`roles/dataplex.workflowAdmin`), requesters (`roles/dataplex.catalogViewer`), and Confidential Space roles (**data collaborator**, **workload author**, **workload operator**).
- **Never Grant `roles/bigquery.filteredDataViewer` Directly:** Let `CREATE ROW ACCESS POLICY` manage it automatically so policy deletion cleanly withdraws filtered visibility.
- **Cross-Project VPC-SC:** Authorized Views evaluate VPC-SC perimeters on both view and source projects. Cross-project Knowledge Catalog `DataProducts` require explicit ingress/egress rules bridging caller, data-product, source, and aspect-type projects (with `bigquery.googleapis.com` and `storage.googleapis.com` dual-listed in restricted and VPC accessible services).
- **Confidential Space Attestation Note:** Bind KMS decrypt access (`roles/cloudkms.cryptoKeyDecrypter`) to a Workload Identity Pool verifying signed image digest, hardware TEE capability (AMD SEV / Intel TDX), and debug-disabled image status. Any optional client-side split-trust envelope encryption tool (such as `STET`) should be validated empirically in a non-production spike before adopting specific CLI flags.
- **Dual-Location Co-Location:** Keep all writable Module `03` datasets, buckets, Authorized Datasets, `DataProducts`, and Clean Room source views co-located in `us-central1`. Reference `US` Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data`, including `tpc_ds_1g`) strictly in read-only `US` jobs—never cross-joined with `us-central1` writable tables.
- **Cost Floor Enforcement:** All BigQuery queries run with `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) and account for BigQuery's `10 MiB` per-referenced-table billing floor on Kimball star-schema joins.

## Deterministic Model Reference (`lakehouse_lab.medallion_model`)

The table aligns Module `03` choices directly to the workshop's seven-dimension architectural spine (see [Blueprint 00](./00_gold_standard_workshop_blueprint.md)):

| Spine Dimension | Module `03` Decision | Primary Enforcement Primitive |
| :--- | :--- | :--- |
| **1. Medallion Tiering** | Hybrid default (WORM Bronze + logical Silver + Gold `DataProducts`) | GCS Bucket Lock, `DataDomain` subdomains, `AspectTypes`, `DataProductService` |
| **2. Multi-Tenancy & Mesh** | Logical pool inside one org; Clean Room / TEE across orgs | Single-org RLS (`FILTER USING`), Data Clean Rooms, Confidential Space |
| **3. Compute & Storage Billing** | `LOGICAL` Bronze vs. `PHYSICAL` Gold + `10 MiB`/table awareness | Per-dataset `storage_billing_model`, `maximum_bytes_billed >= 50 MiB` |
| **4. Dev / QA / Prod Promotion** | Zero-copy CoW clones and Iceberg WAP branches (dropped post-publish) | `CREATE TABLE CLONE`, `CREATE SNAPSHOT TABLE`, Iceberg `fast_forward` |
| **5. Sharing & Borderless Access** | Zero-copy Analytics Hub, Delta Sharing, DP Clean Rooms, TEEs | Linked Datasets, Pub/Sub Stream Sharing, Org Policy CEL Constraints |
| **6. Security & Compliance** | Authorized Datasets (`1` ACL slot) + cross-project VPC-SC rules | `analyticshub` CEL YAML, `roles/dataplex.workflowApprover`, WIF attestation |
| **7. Ingestion & Serving** | Model Gold by consumer shape (Star vs. OBT vs. `RANGE` SCD2) | Optional Zone 0 & Platinum only when justified by a concrete SLA |

For a `100 TiB` Bronze workload across 3 tiers (`5%` daily churn, `30`-day retention, public reference GCS Standard rate `\$0.02/GiB-month` in `lakehouse_lab/pricing.json`, deterministic analytical model):

- **Pure Physical:** `370.00 TiB` (`3.70x`, `\$7,577.60`/mo)
- **Copy-on-Write:** `175.00 TiB` (`1.75x`, `\$3,584.00`/mo)
- **Hybrid Default:** `164.63 TiB` (`1.65x`, `\$3,371.52`/mo — **55.5% storage reduction** vs. Pure Physical while retaining physical WORM Bronze and materialized Gold `DataProducts`)
- **Pure Logical:** `100.00 TiB` (`1.00x`, `\$2,048.00`/mo — lowest storage; requires monitoring repeated BI slot consumption)

## Consequences

- **Positive:** Eliminates unnecessary Silver byte duplication, prevents the `2,500`-ACL outage class, institutionalizes SLA-backed `DataProducts` with auditable approval states, blocks accidental public Analytics Hub exchanges, and closes cross-organization RLS side channels.
- **Trade-Offs & Mitigations:** Authorized Datasets grant future views access automatically (mitigated by CI/CD-only `tables.create`/`update` IAM and PR review). Data Clean Room DP noise reduces precision on sparse cohorts (mitigated by explicit clamping bounds, appropriate `max_groups_contributed`, and using Confidential Space when exact multi-party ML training is required).

## Official Documentation References

- [Lakehouse Key Concepts](https://docs.cloud.google.com/lakehouse/docs/key-concepts)
- [Lakehouse Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Lakehouse IAM and Access Control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control)
- [Lakehouse Manage Table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl)
- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [BigQuery Table Clones](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [BigQuery Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [BigQuery Authorized Views](https://docs.cloud.google.com/bigquery/docs/authorized-views)
- [BigQuery Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets)
- [BigQuery Authorized Routines](https://docs.cloud.google.com/bigquery/docs/authorized-routines)
- [BigQuery Row-Level Security](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [Knowledge Catalog Data Domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview)
- [Knowledge Catalog Data Domain Bindings](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview)
- [Knowledge Catalog Data Products](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview)
- [Knowledge Catalog Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [Analytics Hub Custom Organization Policy Constraints](https://docs.cloud.google.com/bigquery/docs/analytics-hub-custom-constraints)
- [BigQuery Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms)
- [BigQuery Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy)
- [Confidential Space Documentation](https://docs.cloud.google.com/confidential-computing/confidential-space/docs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
