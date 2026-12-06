# Lesson 03.2 — Pure Logical Medallion: Domains, Aspects, Authorized Assets, RLS & Break-It #5

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Spine:** `us-central1` · **Break-It Lab:** **#5** (Domain Binding Non-Revocation, Immutable `AspectType`, Routine Expiry & `2,500`-ACL Wall)
**Navigation:** [Module 03 README](../README.md) · [Prev: Lesson 03.1](../03.1_physical_medallion_and_zero_copy_cow_clones_wap/README.md) · [Lecture 03](../../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [ADR 03](../../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [SQL (`demo.sql`)](./demo.sql) · [Next: Lesson 03.3](../03.3_hybrid_medallion_data_products_approvals_and_modeling/README.md)

## 🧠 Intuition First

Imagine running an international library with `50` departments sharing one central book stack. You would never buy three identical copies of every book just to stamp one "Acquisition", one "Cataloged", and one "Executive Reading Room". Instead, you store the physical volume once, attach machine-readable catalog cards (status, owner, sensitivity), issue department library passes for specific wings, and lend individual chapters through reference desks that never let patrons wander into the basement vault.

A **Pure Logical Medallion** applies that exact architecture on Google Cloud (`1.00x` physical storage amplification):

- **Knowledge Catalog Data Domains & Subdomains** provide the logical business hierarchy independent of physical GCP folders and projects.
- **Knowledge Catalog `AspectTypes` & `Aspects`** attach strongly typed JSON status cards (`product_tier`, `data_stage`, SLA, PII, `dataplex-types.global.contacts`) atomically to entries and columns.
- **Cloud Storage Managed Folders** and **Data Governance Tags** apply sub-prefix and column-level policies without multiplying buckets or tables.
- **Authorized Datasets, Views, Routines & single-org Row-Level Security (RLS)** act as controlled reference desks that filter rows and project curated columns without granting callers direct access to raw Bronze datasets.

> **Math Intuition & Go Deeper:** Connect quota scaling, capacity bounds, and numerical limits to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb).

## Learning Objectives

1. Structure a logical Data Mesh in **Knowledge Catalog** using `DataDomain` business domains, lifecycle subdomains (`raw`, `curated`, `published`), cascading `DataDomainBinding` attachments, and additive `AspectTypes`.
2. Combine **GCS Managed Folders** (UBLA required) and **Resource Manager Data Governance Tags** (`purpose=DATA_GOVERNANCE`) to enforce sub-bucket and column governance in place.
3. Choose accurately between **Authorized Views**, **Authorized Datasets** (bypassing the `2,500`-resource ACL ceiling), and **Authorized Routines** (UDFs, TVFs, stored procedures).
4. Author single-organization **Row-Level Security** policies (`CREATE ROW ACCESS POLICY ... FILTER USING (...)`) without ever manually assigning system-managed `roles/bigquery.filteredDataViewer`.
5. Diagnose and remediate all **Break-It #5** logical governance failures: `DataDomainBinding` non-revocation, immutable `AspectType` breaking changes, Authorized Routine `CREATE OR REPLACE` authorization expiry, and dataset ACL saturation.

## Pure Logical Medallion Topology

```mermaid
flowchart TB
    subgraph Storage["Single Physical Store - 1.00x Amplification (us-central1)"]
        MF["GCS Bucket (UBLA Enabled)<br/>Managed Folders: bronze/ silver/ gold/"]
        BQ["lakehouse_bronze.orders_raw<br/>+ Data Governance Tags (<= 1,000/table)"]
    end

    subgraph Catalog["Knowledge Catalog Logical Plane (dataplex.googleapis.com)"]
        DOM["DataDomain: retail_commerce<br/>Subdomains: raw / curated / published"]
        ASP["AspectType: medallion-tier-spec<br/>(data_stage, product_tier, sla_pct, contains_pii)"]
        SYS["System Aspects<br/>contacts + sensitive-data-protection-profile"]
    end

    subgraph Policy["BigQuery Logical Serving Plane"]
        AD["Authorized Dataset: lakehouse_silver_auth<br/>(1 Source ACL Slot -> Bypasses 2,500 Cap)"]
        TVF["Authorized Routine (TVF)<br/>(Re-authorize after CREATE OR REPLACE)"]
        RLS["Single-Org Row Access Policy<br/>(FILTER USING -> filteredDataViewer)"]
    end

    DOM -.->|"DataDomainBinding"| BQ
    DOM -.->|"DataDomainBinding"| MF
    ASP -.->|"Atomic Entry Aspect"| BQ
    SYS -.->|"Owner & SDP Profile"| BQ
    BQ --> AD
    BQ --> TVF
    AD --> RLS
```

## 1. Knowledge Catalog Domains, Subdomains & `AspectTypes`

As of April 10, 2026, Dataplex Universal Catalog is officially named **Knowledge Catalog**, while its APIs (`dataplex.googleapis.com`), CLIs (`gcloud dataplex`), and IAM roles (`roles/dataplex.*`) remain unchanged:

- **`DataDomain` & Subdomains (`projects.locations.dataDomains`):** Top-level domains usually map 1:1 to business units (for example, `retail_commerce`), while **subdomains** encode Medallion lifecycle stages (**Raw / landing**, **Curated / processing**, **Published / analytics**). Core IAM roles are `roles/dataplex.dataDomainEditor`, `roles/dataplex.dataDomainEntryReader`, and `roles/dataplex.dataDomainViewer`.
- **`DataDomainBinding` (`projects.locations.dataDomains.bindings`):** Binds physical resources—projects, data products, BigQuery datasets/tables, Dataform repositories, Dataproc Metastore databases/tables, Spanner databases, BigLake tables, AlloyDB instances, and Gemini Enterprise Agent Platform datasets—into a domain. Binding a container (project or dataset) **cascades automatically** to descendants unless overridden by a child binding.
- **`AspectTypes` & `Aspects` (`projects.locations.aspectTypes`):** Reusable JSON `MetadataTemplate` schemas supporting `string`, `integer`/`number`, `boolean`, `enum`, `datetime`/`timestamp`, `record`, `array`, and `map`. Instances (`Aspects`) live inside a parent `Entry`, column path (`Schema.<field_name>`), or `EntryLink` for atomic reads/writes. `EntryTypes` can mark critical aspect types as `required`. Deployable as `global` (cross-region) or regional resources. Combine custom Medallion aspects (`product_tier` in `{GOLD_CRITICAL, SILVER_STANDARD, BRONZE_ADHOC}`, `data_stage` in `{raw, curated, published, transient}`, `data_criticality` in `{P0, P1, P2}`, `retention_period_days`) with system aspect `dataplex-types.global.contacts` and `sensitive-data-protection-profile`.

## 2. GCS Managed Folders & Data Governance Tags

- **Cloud Storage Managed Folders:** Attach granular IAM policies directly to logical prefixes (`bronze/`, `silver/`, `gold/`) inside a single bucket (`infra/main.tf` provisions all three via `google_storage_managed_folder`). Managed Folders **require Uniform Bucket-Level Access (UBLA)** and work on both flat and Hierarchical Namespace (HNS) buckets.
- **Data Governance Tags (`purpose=DATA_GOVERNANCE`):** Resource Manager key-value tags attachable to datasets, tables, views (driving conditional IAM via `resource.matchTag()` and `resource.matchTagId()`), and **BigQuery table columns** (`1` governance tag per column, up to **`1,000` unique tags per table**) to trigger column-level security and dynamic data masking.

## 3. Authorized Views vs. Authorized Datasets vs. Authorized Routines

Choose the right layered access primitive to eliminate direct consumer permissions on raw Bronze datasets:

| Attribute | Authorized Views | Authorized Datasets | Authorized Routines |
| :--- | :--- | :--- | :--- |
| **Scope** | Single logical or materialized view | **All current and future views** in a target dataset | Single UDF, Table-Valued Function (TVF), or stored procedure |
| **Source ACL Quota** | `1` slot **per view** toward **`2,500`-resource** dataset ACL cap | **`1` slot total** for the entire dataset | `1` slot **per routine** toward **`2,500`-resource** dataset ACL cap |
| **Permissions to Add View** | `bigquery.datasets.update`, `getIamPolicy`, `setIamPolicy` on **source** | Authorize dataset once; adding views needs `datasets.get` + `tables.getData` on shared source + `tables.create`/`update` on authorized dataset | Dataset ACL update via Console, `bq`, or REST API |
| **Consumer Role** | `roles/bigquery.dataViewer` on view dataset + `roles/bigquery.jobUser` | `roles/bigquery.dataViewer` on authorized dataset (or view) | `roles/bigquery.dataViewer` (incl. `bigquery.routines.get`) on routine dataset |
| **Security & Lifecycle Risk** | Query plans expose view SQL definitions (incl. project/dataset IDs); never embed secrets | Future views auto-inherit source access; restrict `tables.create`/`update` to CI/CD | Stored procedures bypass IAM for DDL/DML; **`CREATE OR REPLACE` / `routines.update` expires authorization** |
| **Location / Replica Limit** | Same region required; VPC-SC checks both projects | Same region; disallowed in secondary replicas | Disallowed in secondary replicas |

### Operational Formula: Dataset ACL Utilization Ratio

For $N_v$ tenant views and $N_r$ authorized routines attached directly to one source dataset against BigQuery's hard cap $C_{\text{acl}} = 2{,}500$:

$$
U_{\text{views}} = \frac{N_v + N_r}{2{,}500}, \qquad U_{\text{auth}} = \frac{1 + N_r}{2{,}500}
$$

```python
import numpy as np

n_views = np.array([100, 1_500, 2_500, 3_200])
u_direct = (n_views + 20) / 2_500.0
u_grouped = np.full_like(n_views, (1 + 20) / 2_500.0, dtype=float)
print("Direct ACL %:", np.round(u_direct * 100, 1))   # [  4.8  60.8 100.8 128.8] -> breaches cap!
print("Auth-DS ACL %:", np.round(u_grouped * 100, 2)) # [0.84 0.84 0.84 0.84]
```

## 4. Single-Organization Row-Level Security (RLS)

BigQuery `CREATE OR REPLACE ROW ACCESS POLICY` restricts visible rows using SQL `FILTER USING (...)` predicates (`SESSION_USER()`, lookup subqueries, or `TRUE` for full-access admins). Creating a policy automatically grants principals in `GRANT TO (...)` the system-managed **`roles/bigquery.filteredDataViewer`** role—**never grant `roles/bigquery.filteredDataViewer` directly via IAM**.

> [!IMPORTANT]
> **Single-Organization Scope Only:** Keep Row-Level Security strictly inside a **single Google Cloud organization**. For cross-organization sharing, move to **Break-It #6** in Lesson `03.4` (Differential Privacy Data Clean Rooms and Confidential Space).

## 5. Break-It #5 — Four Logical Governance Traps & Remediations

| # | Trap Trigger | Root Cause | Production Remediation |
| :---: | :--- | :--- | :--- |
| **5a** | Revoking domain principal's IAM role leaves dataset inside the domain | Preview `DataDomainBinding` checks authorization **only at creation time**; IAM revocation does **not** unbind automatically | Run explicit `dataDomains.bindings.delete` in offboarding automation and reconcile bindings daily |
| **5b** | Renaming a field, narrowing a type, or deleting an `enum` value on an existing `AspectType` fails | `AspectType` `MetadataTemplate` schemas allow **only additive changes** after creation | Add new optional fields only, or publish a versioned ID (`medallion-tier-spec-v2`) with dual-read migration |
| **5c** | Redeploying an Authorized TVF with `CREATE OR REPLACE` immediately breaks downstream consumer queries | `CREATE OR REPLACE` and `routines.update` **expire the routine's authorization**; stale ACL entries take up to `24` hours to clear | Remove the stale routine ACL entry on the source dataset explicitly, then re-authorize the updated routine in CI/CD |
| **5d** | Registering tenant view `#2,501` directly on Bronze dataset fails | Hard **`2,500` total authorized resources** ceiling per BigQuery dataset ACL | Consolidate views into a CI/CD-locked **Authorized Dataset** (`1` ACL slot) |

## 6. Files in This Lesson & How to Run

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating Knowledge Catalog `AspectType` JSON schemas, reproducing all 4 Break-It `#5` contracts deterministically, and running guarded `us-central1` Authorized View / TVF / RLS SQL |
| [`demo.sql`](./demo.sql) | Pure GoogleSQL creating `us-central1` Silver view, parameterized Table-Valued Function, single-org `CREATE OR REPLACE ROW ACCESS POLICY`, and `GRANT` checks |
| [`demo.py`](./demo.py) | CLI driver (`--print-plan`, `--sql-dry-run`, and live `LIVE-CORE` execution) with local Break-It `#5` validators |
| [`exercise.sql`](./exercise.sql) / [`exercise.py`](./exercise.py) | Hands-on lab: build `audit_logical_medallion_guards()` catching all four Break-It `#5` conditions (`exercise.py` raises `NotImplementedError` until solved) |
| [`solution.sql`](./solution.sql) / [`solution.py`](./solution.py) | Complete reference solution with `AspectType` compatibility diff, stale routine refresh plan, binding reconciliation, and lookup-table RLS policy |

```bash
# Run from the repository root:
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/solution.py --print-plan
```

## 7. Hands-On Exercise Brief

1. In [`exercise.py`](./exercise.py), implement `audit_logical_medallion_guards()` to inspect: (a) a pair of `AspectType` schemas `(old_fields, new_fields)` rejecting removed fields, changed types, or dropped `enum` values; (b) `DataDomainBinding` entries whose IAM principal was revoked; (c) an Authorized Routine updated via `CREATE OR REPLACE` requiring stale-entry removal; and (d) dataset ACL counts `> 2,500` recommending consolidation into an Authorized Dataset.
2. In [`exercise.sql`](./exercise.sql), add a lookup-table-backed `CREATE OR REPLACE ROW ACCESS POLICY` plus an admin `FILTER USING (TRUE)` policy on `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`.

## Official Documentation References

- [Knowledge Catalog Data Domains Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview)
- [Knowledge Catalog Data Domain Bindings Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview)
- [BigQuery Authorized Views](https://docs.cloud.google.com/bigquery/docs/authorized-views)
- [BigQuery Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets)
- [BigQuery Authorized Routines](https://docs.cloud.google.com/bigquery/docs/authorized-routines)
- [BigQuery Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Lakehouse IAM and Access Control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control)
- [Lakehouse Manage Table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl)
- [Lakehouse Credential Vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
