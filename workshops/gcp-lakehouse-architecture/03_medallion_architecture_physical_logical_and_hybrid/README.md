# Module 03 — Medallion Architecture: Physical, Logical, Copy-on-Write & Hybrid

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Profile:** All four lessons `LIVE-CORE` · Writable Spine: `us-central1` · Public Read-Only References: `US`
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 03](../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [ADR 03](../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) · [Official References](../references/README.md)

## Overview

The Medallion model—organizing data into **Bronze** (raw, replayable source-of-record), **Silver** (conformed, deduplicated, enriched), and **Gold** (curated, domain-owned serving products)—is a **logical contract**, not a mandate to copy every byte three times. Naive physical pipelines pay a **3x Medallion Hop Tax** in duplicated storage, redundant ETL compute, snapshot churn, and end-to-end latency.

Module `03` dissects all **four Google Cloud Lakehouse implementation patterns** for Medallion tiering, multi-tenancy, and data sharing:

1. **Pure Physical Medallion:** Immutable WORM Bronze buckets (`Bucket Lock`) plus separate datasets, buckets, and Lakehouse catalogs per tier.
2. **Copy-on-Write (CoW) / Zero-Copy Bridge:** BigQuery `CREATE TABLE CLONE`, Table Snapshots, and Apache Iceberg Write-Audit-Publish (WAP) branches and tags.
3. **Pure Logical Medallion:** Knowledge Catalog Data Domains and Subdomains, `AspectTypes`, GCS Managed Folders, Data Governance Tags, Authorized Views, Authorized Datasets, Authorized Routines, and single-org Row-Level Security (RLS).
4. **Hybrid Enterprise Default & Zero-Copy Sharing:** Immutable physical WORM Bronze, logical Silver views, certified materialized Gold Knowledge Catalog `DataProducts` with `ApprovalWorkflowService` `changeRequests`, BigQuery Sharing (Analytics Hub), Differential Privacy Data Clean Rooms, and Confidential Space TEEs.

## Four-Way Medallion Decision Flow

```mermaid
flowchart TB
    Raw["Immutable Bronze Source<br/>(us-central1 GCS HNS / BQ LOGICAL)"]
    Q1{"Separate WORM, KMS/EKM,<br/>or VPC-SC perimeter?"}
    Q2{"Need isolated QA / ML<br/>or atomic WAP swap?"}
    Q3{"Cross-organization<br/>untrusted consumer?"}
    Phys["Pure Physical Tier<br/>(Separate Bucket / Dataset / Catalog)"]
    CoW["Copy-on-Write Bridge<br/>(BQ CLONE / Snapshot / Iceberg WAP)"]
    Log["Pure Logical Tier<br/>(Domains / Aspects / Authorized Dataset / RLS)"]
    Hyb["Hybrid Certified DataProduct<br/>(WORM Bronze + Logical Silver + Gold Assets)"]
    Share["Analytics Hub / DP Clean Room<br/>or Confidential Space TEE"]

    Raw --> Q1
    Q1 -- "Yes" --> Phys
    Q1 -- "No" --> Q2
    Q2 -- "Yes" --> CoW
    Q2 -- "No" --> Q3
    Q3 -- "Yes" --> Share
    Q3 -- "No" --> Log
    Phys --> Hyb
    CoW --> Hyb
    Log --> Hyb
```

## Lesson Roadmap

Every lesson executes on the JVM-free Python 3.12 `uv` runtime (`lakehouse_lab/`) with co-located writable assets in `us-central1` and enforces BigQuery's `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default).

| Lesson | Execution Tag | Break-It Lab | Core Focus | Launch Artifacts |
| :--- | :---: | :---: | :--- | :--- |
| [03.1 — Pure Physical Medallion & Zero-Copy CoW Clones / WAP](./03.1_physical_medallion_and_zero_copy_cow_clones_wap/README.md) | `LIVE-CORE` | — | WORM Bronze, separate buckets/datasets/catalogs, `CREATE TABLE CLONE`, Table Snapshots, Iceberg WAP branches/tags + auto-GC skip caveat, Formula #2 (Medallion storage amplification) | [README](./03.1_physical_medallion_and_zero_copy_cow_clones_wap/README.md) · [Notebook](./03.1_physical_medallion_and_zero_copy_cow_clones_wap/demo.ipynb) · [SQL](./03.1_physical_medallion_and_zero_copy_cow_clones_wap/demo.sql) |
| [03.2 — Pure Logical Medallion: Domains, Aspects, Authorized Assets & RLS](./03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/README.md) | `LIVE-CORE` | **#5** | Knowledge Catalog `DataDomain`/`Subdomain`, `AspectTypes`, GCS Managed Folders, Data Governance Tags, Authorized Views vs. Authorized Datasets (`2,500`-ACL ceiling) vs. Authorized Routines, single-org RLS (`FILTER USING`) | [README](./03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/README.md) · [Notebook](./03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/demo.ipynb) · [SQL](./03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/demo.sql) |
| [03.3 — Hybrid Medallion, Certified Data Products, Approvals & Modeling](./03.3_hybrid_medallion_data_products_approvals_and_modeling/README.md) | `LIVE-CORE` | — | Hybrid enterprise topology, `DataProducts` (`50` assets, `3` `AccessGroups`), `ApprovalWorkflowService` `changeRequests` (`<= 250`-op batch, no rollback, `90`-day TTL), Kimball Star (`tpc_ds_1g` schema concepts), OBT, Data Vault 2.0, `RANGE<DATE>` SCD2, Zone 0 / Platinum, eliminating the 3x Hop Tax | [README](./03.3_hybrid_medallion_data_products_approvals_and_modeling/README.md) · [Notebook](./03.3_hybrid_medallion_data_products_approvals_and_modeling/demo.ipynb) · [SQL](./03.3_hybrid_medallion_data_products_approvals_and_modeling/demo.sql) |
| [03.4 — Analytics Hub, Differential Privacy Clean Rooms, Confidential Space & TCO](./03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/README.md) | `LIVE-CORE` | **#6** | BigQuery Sharing Linked Datasets, Stream Sharing, Marketplace, Custom Org Policy CEL Constraints, `WITH DIFFERENTIAL_PRIVACY` + Clean Room `epsilon_budget`/`delta_budget` vs. Confidential Space TEEs, Delta Sharing, deterministic 4-pattern TCO comparator | [README](./03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/README.md) · [Notebook](./03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/demo.ipynb) · [SQL](./03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/demo.sql) |

## Deterministic Storage Amplification Baseline

The table summarizes **Formula #2** from `lakehouse_lab.medallion_model.compare_medallion_patterns()` for an illustrative **10 TiB Bronze** workload across 3 tiers, 5% daily churn, and 30-day retention (deterministic analytical pricing model using dated public reference GCS Standard rates in `lakehouse_lab/pricing.json`, not live cloud billing).

| Pattern | Effective Total (TiB) | Amplification Factor | Illustrative Monthly Storage (`USD`) | Primary Boundary Mechanism |
| :--- | :---: | :---: | :---: | :--- |
| **Pure Physical** | `37.00` | `3.70x` | `\$757.76` | Separate physical copies per tier + 7-day Time Travel churn on derived tiers |
| **Copy-on-Write** | `17.50` | `1.75x` | `\$358.40` | Zero-copy clones / snapshots / WAP branches diverging only on mutated blocks |
| **Pure Logical** | `10.00` | `1.00x` | `\$204.80` | Single physical store exposed via Domains, `AspectTypes`, Authorized Datasets & RLS |
| **Hybrid Default** | `16.46` | `1.65x` | `\$337.15` | Immutable physical Bronze + logical Silver views + materialized Gold `DataProducts` |

## Break-It Labs in Module 03

| Break-It | Lesson | Failure Mode Demonstrated | Production Remediation |
| :---: | :---: | :--- | :--- |
| **#5** | `03.2` | `DataDomainBinding` Preview non-revocation after IAM removal, immutable `AspectType` destructive edit rejection, and Authorized Routine `CREATE OR REPLACE` authorization expiry (plus hitting the `2,500`-resource dataset ACL ceiling) | Explicitly delete bindings on offboarding, evolve `AspectTypes` additively or version the ID, drop stale routine ACL entries before re-authorizing, and consolidate views into an **Authorized Dataset** |
| **#6** | `03.4` | Cross-organization Row-Level Security side-channel leakage (differencing, timing, and error-oracle probing across untrusted orgs) | Replace cross-org RLS with a **BigQuery Data Clean Room** enforcing `WITH DIFFERENTIAL_PRIVACY` (`epsilon_budget` / `delta_budget` + `join_restriction_policy`), or **Confidential Space** TEE attestation for multi-party ML |

## Companion Reference Reading & Quick Verification

- **Deep-Dive Chapter:** [Lecture 03 — Medallion Architecture: Physical, Logical, Copy-on-Write & Hybrid](../lectures/03_medallion_architecture_physical_logical_and_hybrid.md)
- **Architecture Decision Record:** [ADR 03 — Four-Way Medallion, Clean Rooms & Certified Data Products](../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md)
- **Foundational Math Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Probability & Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Distributed Aggregation & Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
- **Official Seed Schema:** [`data/seed_lakehouse_tables.sql`](../data/seed_lakehouse_tables.sql)
- **Offline Plan Check (zero GCP credentials required):**

```bash
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.1_physical_medallion_and_zero_copy_cow_clones_wap/demo.py --print-plan
```

## Official Documentation References

- [Google Cloud Lakehouse Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [BigQuery Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [Knowledge Catalog Data Domains Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview)
- [Knowledge Catalog Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview)
- [BigQuery Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets)
- [BigQuery Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms)
- [BigQuery Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy)
- [Confidential Space Overview](https://docs.cloud.google.com/confidential-computing/confidential-space/docs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
