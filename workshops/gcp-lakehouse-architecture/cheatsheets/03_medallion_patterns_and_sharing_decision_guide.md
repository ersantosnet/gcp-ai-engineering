# Cheatsheet 03 — Four-Way Medallion Patterns & Data Sharing Decision Guide

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `03` (`03.1`–`03.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 03](../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) | [ADR 03](../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Decision guide comparing Pure Physical, Zero-Copy Copy-on-Write (`CoW`), Logical, and Hybrid Medallion architectures, authorized access primitives, Knowledge Catalog `DataProducts`, `ApprovalWorkflowService`, Analytics Hub, Differential Privacy Clean Rooms, and Confidential Space.

## 1. Four-Way Medallion Pattern Selector (Formula #2)

Avoid the **3x Hop Tax** (blindly copying every byte through Bronze -> Silver -> Gold physical tables with separate ETL jobs, Time Travel windows, and orchestration latencies). Pick the lightest physical boundary that satisfies your SLA, compliance, and compute profile.

| Pattern | Physical Storage Layout | Amplification Factor (`3` tiers, `5%` daily churn, `30d` retention) | Query Compute Cost | Primary Mechanisms | Best-Fit Workload |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **Pure Physical** | Separate immutable Bronze, materialized Silver, materialized Gold | `~3.70x` (`tiers + (tiers-1) * churn * min(ret, 7)`) | Lowest on Gold BI scans | WORM Bronze GCS, scheduled MERGE/SQLX, independent CMEK/retention per tier | Strict regulatory replay, heavy multi-join deduplication, independent regional SLAs |
| **Zero-Copy CoW (`CLONE` / WAP)** | Single base table + diverged delta blocks only | `~1.75x` (drops to `1.0x` at zero mutation) | Low (reads shared base blocks directly) | `CREATE TABLE CLONE`, Table Snapshots, Iceberg WAP branches & tags | QA/staging environments, Write-Audit-Publish release gates, hotfix isolation |
| **Pure Logical** | Single physical Bronze store; Silver & Gold are views/domains | **`1.00x`** | Highest (re-evaluates transform SQL per query unless cached/MV) | Knowledge Catalog Data Domains, `AspectTypes`, Authorized Views/Datasets/Routines, RLS | Low-to-moderate query QPS, rapid schema iteration, zero-copy cost containment |
| **Hybrid (Recommended Default)** | Physical Bronze + logical Silver views + materialized Gold `DataProducts` | `~1.65x` | Low on Gold consumers; low ETL cost on Silver | Physical WORM Bronze, logical Silver transforms, materialized Gold tables/MVs + certified `DataProducts` | Enterprise multi-domain platforms balancing storage cost, freshness, and sub-second BI |

```python
from lakehouse_lab.medallion_model import compare_medallion_patterns

# Returns 4 deterministic dicts ordered: physical, copy_on_write, logical, hybrid
rows = compare_medallion_patterns(
    bronze_tb=50.0, daily_churn_pct=5.0, retention_days=30, tier_count=3
)
```

### Zero-Copy Clones vs. Table Snapshots vs. Iceberg WAP

| Primitive | Mutability | Billing Model | Watchpoint |
| :--- | :--- | :--- | :--- |
| **BigQuery `CREATE TABLE CLONE`** | Writable independent copy | Zero upfront copy; billed only for mutated/added blocks and blocks deleted from base. | Same region/location as base table required. |
| **BigQuery Table Snapshot** | Read-only point-in-time | Zero duplicate cost while base blocks stay unchanged; retains past 7-day Time Travel. | Pin with explicit `expiration_timestamp` to control orphaned-block growth. |
| **Iceberg WAP (`BRANCH` / `TAG`)** | Branch writable; tag immutable | Metadata pointers over shared Parquet files. | **Auto-GC skips** snapshots pinned by tags/branches; drop merged WAP branches automatically. |

## 2. Logical Medallion Governance & Authorized Assets

| Mechanism | Access Boundary | Hard Quota / Limit | Break-It `#5` Operational Trap |
| :--- | :--- | :--- | :--- |
| **Authorized Views** | Per-view allowlist on source dataset | Counts toward source dataset **`2,500`-entry** access ACL ceiling. | Managing hundreds of individual authorized views exhausts the dataset ACL cap. |
| **Authorized Datasets** | Authorizes *all* views in target dataset in **1** ACL entry | Bypasses per-view `2,500`-ACL bottleneck cleanly. | Anyone with `bigquery.tables.create` in the target dataset can publish a new view reading the source dataset — tightly restrict writers! |
| **Authorized Routines** | Parameterized SQL UDFs / TVFs computing filtered/aggregated outputs | Ideal for safe cross-domain lookups and parameterized KPIs. | **Break-It `#5`:** Recreating a routine with changed signature or dropping/recreating expires authorization; verify `authorized_routine` entry after `CREATE OR REPLACE` deployment workflows. |
| **Row-Level Security (`RLS`)** | `CREATE ROW ACCESS POLICY ... GRANT TO (...) FILTER USING (...)` | Requires `roles/bigquery.filteredDataViewer` for filtered callers; omitting `TRUE` admin policy hides all rows from non-matching users. | **Side-channel risk:** Unconstrained group-by/count predicates across org boundaries leak single-row membership (mitigate with Differential Privacy in Clean Rooms). |
| **Knowledge Catalog Data Domains** | Logical business-domain hierarchy (`Domain` -> `Subdomain`) | Bound via `DataDomainBinding`. | **Break-It `#5`:** Removing an asset from a `DataDomainBinding` **does not automatically revoke** underlying BigQuery/GCS IAM grants granted separately. |
| **`AspectTypes`** | Structured metadata schemas attached to entries | Schema fields evolve compatibly only. | **Break-It `#5`:** Breaking changes to existing `AspectType` field types/requirements fail because published field definitions are immutable; version into a new `AspectType` instead. |

```sql
-- Idempotent Row-Level Security policy scoped by authenticated session user region
CREATE OR REPLACE ROW ACCESS POLICY rls_region_orders
ON `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
GRANT TO ('group:emea-analysts@example.com')
FILTER USING (region_code = 'EMEA');
```

## 3. Hybrid `DataProducts`, `ApprovalWorkflowService` & Data Modeling

### Certified `DataProducts` & Governance Approvals

| Object | Verified Quotas & Contract | Operational Notes |
| :--- | :--- | :--- |
| **`DataProduct`** | Up to **`50` assets** and **`3` `AccessGroups`** per Data Product (for example, `readers`, `analysts`, `stewards`). | Packages Gold tables, views, routines, documentation, DQ scores, and contracts into one discoverable marketplace unit. |
| **`ApprovalWorkflowService` (`changeRequests`)** | Batch size **`<= 250` operations** · **`90`-day TTL** · **No automatic rollback** on partial apply. | Lifecycle states: `NEW` -> `APPROVED` / `REJECTED` / `EXPIRED` / `REVOKED`. Validate dry-run preconditions before approval because applied operations require forward compensating changes. |
| **Zone 0 & Platinum Extensions** | Zone 0 = ephemeral landing/quarantine; Platinum = external/AI-ready published views or feature views. | Keep Zone 0 outside general analyst read IAM; enforce DQ gates before promoting to Bronze/Silver. |

### Gold & Silver Modeling Trade-Offs

| Model | Storage & Join Profile | Best Fit |
| :--- | :--- | :--- |
| **Star Schema** *(e.g., `tpc_ds_1g`)* | Normalized dimensions + lean fact tables | Conformed enterprise metrics across LookML / MetricFlow with shared dimensions. |
| **One Big Table (`OBT`)** | Pre-joined wide columnar/nested table (`STRUCT`/`ARRAY`) | High-QPS BI Engine dashboards and BigQuery ML training where repeated shuffle joins hurt latency. |
| **Data Vault 2.0** | Hubs, Links, Satellites (insert-only) | Multi-ERP/M&A auditability and parallel ingestion when source schemas change constantly. |
| **`RANGE` SCD Type 2** | Native `RANGE<DATE>` / `RANGE<TIMESTAMP>` intervals | Point-in-time regulatory reporting and exact temporal joins via `RANGE_INTERSECT`. |

## 4. External Data Sharing, Clean Rooms & Privacy Comparison

| Sharing Pattern | Data Movement | Privacy Guarantee | Key Controls & Limits |
| :--- | :---: | :--- | :--- |
| **Analytics Hub Linked Datasets** | Zero-copy (subscriber pays query compute) | Standard IAM, RLS, CLS, authorized views | Supports **Stream Sharing** (Pub/Sub) and Marketplace; govern egress via **Custom Org Policy Constraints** (`DataExchange` / `Listing` CEL YAML). |
| **Delta Sharing** | Zero-copy open protocol | Share/schema/table token or OIDC auth | Primary protocol for SAP Business Data Cloud (`SAP BDC`) and external Delta/Spark consumers. |
| **Analytics Hub Data Clean Rooms + Differential Privacy** | Zero-copy subscriber query execution | Mathematical `(epsilon, delta)` privacy bound against re-identification | **`WITH DIFFERENTIAL_PRIVACY`** (`OPTIONS(epsilon=..., delta=..., max_groups_contributed=..., privacy_unit_column=...)`) + input clamping + Clean Room cumulative `epsilon_budget` / `delta_budget` (**Break-It `#6`**: budget exhaustion halts further queries instead of leaking records). |
| **Confidential Space (TEE)** | Encrypted inputs attested inside hardware enclave | Hardware memory encryption (`AMD SEV` / `Intel TDX`) + cryptographic OIDC attestation of signed container image | Multi-party ML training, private set intersection, and proprietary algorithm protection where even the cloud operator and collaborators cannot inspect raw plaintext. Verify current `STET` encryption-tooling support in official Confidential Space docs before adopting in production. |

```sql
-- Differential Privacy aggregate with explicit privacy unit, clamping, and group-contribution cap
SELECT WITH DIFFERENTIAL_PRIVACY
  OPTIONS (
    epsilon = 1.0,
    delta = 1e-6,
    max_groups_contributed = 2,
    privacy_unit_column = customer_id
  )
  region_code,
  COUNT(*) AS noisy_order_count,
  AVG(amount_usd, 0, 5000) AS clamped_avg_order_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
GROUP BY region_code;
```

## Official Documentation

- [BigQuery Table Clones](https://docs.cloud.google.com/bigquery/docs/table-clones-intro) · [Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [Authorized Views](https://docs.cloud.google.com/bigquery/docs/authorized-views) · [Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets) · [Authorized Routines](https://docs.cloud.google.com/bigquery/docs/authorized-routines)
- [Row-Level Security](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro) · [Column-Level Security](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Knowledge Catalog Data Domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview) · [Data Domain Bindings](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview) · [Data Products](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) · [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [Analytics Hub Custom Constraints](https://docs.cloud.google.com/bigquery/docs/analytics-hub-custom-constraints) · [Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms) · [Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy) · [Confidential Space](https://docs.cloud.google.com/confidential-computing/confidential-space/docs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
