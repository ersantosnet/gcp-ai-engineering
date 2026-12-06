# Lesson 03.3 — Hybrid Medallion, Certified Data Products, Approvals & Analytical Modeling

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Spine:** `us-central1` · **Break-It Lab:** None (Enterprise Default Blueprint)
**Navigation:** [Module 03 README](../README.md) · [Prev: Lesson 03.2](../03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/README.md) · [Lecture 03](../../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [ADR 03](../../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [SQL (`demo.sql`)](./demo.sql) · [Next: Lesson 03.4](../03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/README.md)

## 🧠 Intuition First

Neither extreme works everywhere in an enterprise. Pure Physical copies every table three times—paying a **3x Medallion Hop Tax** in storage, slot consumption, and batch delay even when Silver only renames columns and drops nulls. Pure Logical keeps storage at `1.00x`, yet forces `400` executive dashboards and AI agents to re-run the same expensive deduplication and temporal join on every single query.

The **Hybrid Enterprise Medallion** works like a modern restaurant kitchen. Raw ingredients sit locked in cold storage (immutable physical WORM **Bronze**). Prep recipes stay lightweight and composable—sliced on demand for rare dishes, prepped ahead only for heavy sauces (predominantly logical **Silver** views plus selective materialization for CDC or temporal SCD2). Finally, signature menu items are plated to strict portion, allergen, and timing standards with a formal order ticket (**certified materialized Gold Knowledge Catalog `DataProducts`** governed by **`ApprovalWorkflowService` `changeRequests`**).

Inside those tiers, **Medallion defines trust maturity, while modeling defines table shape**: Kimball Star Schema, One Big Table (OBT), Data Vault 2.0, and native GoogleSQL `RANGE<DATE>` SCD Type 2 each solve a different engineering bottleneck.

> **Math Intuition & Go Deeper:** Connect columnar projection, batch amortization, and join scan economics to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb).

## Learning Objectives

1. Assemble the **Hybrid Enterprise Medallion** in `us-central1`: immutable WORM Bronze (`LOGICAL` billing), logical Silver views with selective temporal materialization, and materialized Gold `DataProducts` (`PHYSICAL` billing) that avoid the 3x Medallion Hop Tax.
2. Package Gold assets into **Knowledge Catalog `DataProducts`** honoring the **`50`-asset same-location cap**, **`3`-`AccessGroups` cap**, contract aspects, and cross-project VPC Service Controls ingress/egress rules.
3. Operate **`ApprovalWorkflowService` `changeRequests`** safely across all five lifecycle states (`NEW`, `APPROVED`, `REJECTED`, `EXPIRED`, `REVOKED`), enforcing **`<= 250` operations per batch**, **idempotent chunking (zero transactional rollback)**, and the **`90`-day TTL**.
4. Implement and benchmark **Kimball Star Schema** (drawing on `tpc_ds_1g` schema concepts), **One Big Table (OBT)**, **Data Vault 2.0** (Hubs/Links/Satellites), **`RANGE<DATE>` temporal SCD Type 2**, and selective **Zone 0 / Platinum** extensions in pure GoogleSQL.

## Hybrid Medallion & Approval Workflow Architecture

```mermaid
flowchart LR
    Z0["Zone 0 (Optional)<br/>Transient Quarantine"] -.->|"Validated"| B["Bronze (Physical WORM)<br/>GCS Bucket Lock + BQ LOGICAL"]
    B -.->|"Logical Silver Views<br/>(0 Extra Bytes)"| S["Silver Subdomain<br/>Data Vault 2.0 & Temporal RANGE SCD2"]
    S -->|"Materialize Hot SLAs"| G["Gold Serving (BQ PHYSICAL)<br/>Star Schema / OBT"]
    G -.->|"Ultra-Low Latency"| P["Platinum (Optional)<br/>MVs / BI Engine / Feature Store"]
    G --> DP["Certified Knowledge Catalog DataProduct<br/>(<= 50 Same-Location Assets, <= 3 AccessGroups)"]
    CR["ApprovalWorkflowService<br/>changeRequests (<= 250 ops, No Rollback, 90d TTL)"] -->|"APPROVED"| DP
```

## 1. Certified Knowledge Catalog `DataProducts`

Knowledge Catalog `DataProduct` resources (`projects.locations.dataProducts` / `DataProductService`) turn raw technical tables into SLA-backed business products:

| Component | API / Resource Contract | Hard Limit or Operational Invariant |
| :--- | :--- | :--- |
| **`DataProduct`** | `ownerEmails`, rich-text `overview`, custom aspects, and system **contract** aspects (refresh cadence, frequency, thresholds) | Regional resource; publish certified products in `us-central1` matching writable data |
| **`DataAsset`** | Child resource (`dataProducts.dataAssets`) referencing BigQuery (datasets, tables, views, routines, models, external tables), GCS buckets, Gemini Enterprise Agent Platform (datasets, models), or Iceberg REST Catalog (catalogs, namespaces, tables) | **Max `50` assets** per `DataProduct`, all in the **same Google Cloud location** |
| **`AccessGroups`** | Consumer-friendly aliases (for example, `Analyst`, `Steward`, `MlReader`) mapped to Google Groups or producer service accounts | **Max `3` `AccessGroups`** per `DataProduct` |
| **`accessGroupConfigs`** | Per-`DataAsset` map translating each alias to concrete IAM roles (for example, `roles/bigquery.dataViewer`) | Least privilege per asset inside the same product bundle |
| **Access Request & Mesh VPC-SC** | Consumers invoke `dataProducts.requestAccess` (`roles/iam.serviceAccountTokenCreator` for SA impersonation) | Cross-project Data Mesh requires explicit **VPC-SC ingress/egress rules** bridging caller, data-product, source, and aspect-type projects |

## 2. `ApprovalWorkflowService` (`changeRequests`) Lifecycle & Guardrails

`ApprovalWorkflowService` (`projects.locations.changeRequests`) governs both **data product access requests** (`dataProductAccessRequest`) and **metadata proposals** across four request entrypoints:

| Workflow Method | Target Resource | Scope & Operational Detail |
| :--- | :--- | :--- |
| `dataProducts.requestAccess` | `DataProduct` | Creates a `dataProductAccessRequest` bound to one of the product's `<= 3` `AccessGroups` (`roles/iam.serviceAccountTokenCreator` for producer SA impersonation) |
| `glossaries:requestGlossaryChange` | Business Glossary | Single-resource glossary term or category proposal routed to domain stewards (private preview) |
| `entryGroups:requestCatalogChange` | `EntryGroup` / `Entry` | Single-resource entry or aspect update proposal for human-in-the-loop review (private preview) |
| `entryGroups:requestBatchMetadataChange` | `EntryGroup` | Bulk proposal accepting **up to `250` operations** per request with **no transactional rollback** (private preview) |

- **Exact States (`5`):** `NEW` -> `APPROVED` (can later transition to `REVOKED`), `REJECTED`, or `EXPIRED`.
- **Supported Actions:** `approve`, `reject`, `patch` (allowed only while `NEW`), and `delete`.
- **Separation-of-Duties Roles:**
  - Requester: `roles/dataplex.catalogViewer`
  - Approver: `roles/dataplex.workflowApprover`, `roles/dataplex.catalogEditor`, or `roles/dataplex.entryOwner`
  - Administrator: `roles/dataplex.workflowAdmin`

```mermaid
stateDiagram-v2
    [*] --> NEW: "Submit changeRequest (90d TTL)"
    NEW --> NEW: "patch() while NEW"
    NEW --> APPROVED: "approve() by workflowApprover"
    NEW --> REJECTED: "reject() with review note"
    NEW --> EXPIRED: "Auto-expire at day 90"
    APPROVED --> REVOKED: "revoke() consumer grant"
```

> [!WARNING]
> **Three Non-Negotiable `changeRequests` Batch Guardrails:**
> 1. **`<= 250` Operations Per Batch:** `requestBatchMetadataChange` rejects batches larger than `250` operations. Always split large catalog updates into deterministic chunks of `<= 250`.
> 2. **No Transactional Rollback:** Batch approvals execute **without all-or-nothing rollback**. If operation `#180` fails, operations `#1`–`#179` remain applied. Make every operation idempotent and write a client-side checkpoint log before submitting.
> 3. **`90`-Day TTL:** Unreviewed `NEW` requests transition automatically to `EXPIRED` after **`90` days**. Alert approvers at day `60` so critical onboarding workflows do not silently stall.

### Example Certified `DataProduct` JSON Contract

```json
{
  "dataProductId": "retail-gold-revenue-v1",
  "location": "us-central1",
  "ownerEmails": ["retail-data-owner@acme.example.com"],
  "accessGroups": {
    "analyst": { "principal": "group:retail-analysts@acme.example.com" },
    "steward": { "principal": "group:retail-stewards@acme.example.com" },
    "ml_reader": { "principal": "group:retail-ml-readers@acme.example.com" }
  },
  "contract": { "refreshCadence": "HOURLY", "freshnessThresholdMinutes": 90 }
}
```

## 3. Dimensional & Analytical Modeling Patterns (Avoiding the 3x Hop Tax)

| Pattern | Core Structure | Best Tier | BigQuery / Lakehouse Advantage | Key Caveat |
| :--- | :--- | :---: | :--- | :--- |
| **Kimball Star Schema** | Central fact table joined to conformed dimensions (mirrors `tpc_ds_1g` in public `US` `gs://lakehouse-public-data`: `store_sales` + `date_dim` + `customer` + `item`) | Gold (Conformed BI) | Shared dimension definitions across LookML & MetricFlow; easy dimension updates | Joins across `K` tiny tables trigger BigQuery's `10 MiB` per-table minimum charge (Formula #5) |
| **One Big Table (OBT)** | Denormalized wide table with optional nested `ARRAY<STRUCT<...>>` | Gold / Platinum (High-Fanout BI & ML) | Zero join shuffle; Capacitor/Parquet reads only projected columns | Dimension attribute updates rewrite affected partitions |
| **Data Vault 2.0** | `Hub` (business key + `SHA256` hash key), `Link` (relationship keys), `Satellite` (time-sliced descriptive attributes) | Silver (Multi-Source Auditable Integration) | Parallel insert-only loading from dozens of ERPs with full audit lineage | Deep runtime joins; materialize Gold Point-in-Time (`PIT`) or Star tables for BI |
| **`RANGE<DATE>` Temporal SCD2** | Native half-open `[start, end)` `RANGE<DATE>` column (`lakehouse_silver.customer_tier_scd2`) | Silver & Gold | Exact point-in-time joins (`RANGE_CONTAINS`), overlaps (`RANGE_INTERSECT`), and coalescing (`RANGE_SESSIONIZE`) without `BETWEEN` boundary bugs | Enforce non-overlapping intervals per key via Data Quality assertions |
| **Zone 0 & Platinum** | **Zone 0:** transient quarantine pre-Bronze; **Platinum:** Materialized Views, BI Engine, or Feature Store post-Gold | Pre-Bronze / Post-Gold | Isolates toxic/unverified drops (Zone 0) and hits sub-second serving SLAs (Platinum) | **Opt-in only**—never add extra hops unless a concrete SLA or security boundary requires them |

*Dual-Location Note on `tpc_ds_1g`:* The read-only Borderless Lakehouse Public Dataset `gs://lakehouse-public-data` (`US` multi-region) publishes the canonical `tpc_ds_1g` star-schema tables. In this `LIVE-CORE` lesson we build a self-contained, co-located Kimball Star Schema inside writable **`us-central1`** datasets so no query ever mixes `US` public datasets with `us-central1` writable tables.

### Operational Formulas: Batch Chunking & Star-vs-OBT Join Billing Floor

Given $M$ pending metadata operations and a $K$-table on-demand BigQuery join whose table scan sizes are $b_1, \dots, b_K$ bytes (with BigQuery's $10\text{ MiB} = 10{,}485{,}760\text{ B}$ per-table floor, Formula #5):

$$
N_{\text{batches}} = \left\lceil \frac{M}{250} \right\rceil, \qquad B_{\text{billed}} = \sum_{i=1}^{K} \max(b_i, 10{,}485{,}760)
$$

```python
import math
from lakehouse_lab.medallion_model import bigquery_join_billing_floor

batches_needed = math.ceil(620 / 250)  # 3 idempotent chunks (250, 250, 120)
star_4tbl = bigquery_join_billing_floor(table_actual_bytes=[8_192, 4_096, 4_096, 2_048])
obt_1tbl = bigquery_join_billing_floor(table_actual_bytes=[18_432])
print(batches_needed, star_4tbl["billed_bytes"], obt_1tbl["billed_bytes"])
# 3  41943040 (40 MiB across 4 tiny tables)  10485760 (10 MiB on 1 OBT)
```

## 4. Eliminating the 3x Medallion Hop Tax

Before materializing a Silver or Zone 0 / Platinum table, pass it through a **3-question materialization gate**:

1. **Compute reuse:** Do at least 3 downstream queries or pipelines pay a heavy shuffle/dedup/window cost on every read? If not, keep Silver as a **logical view**.
2. **Boundary change:** Does the tier cross a WORM retention, KMS/EKM key, VPC-SC perimeter, or storage-billing (`LOGICAL` -> `PHYSICAL`) boundary? If yes, materialize.
3. **Engine or SLA requirement:** Does an external serving SLA demand BI Engine, Materialized Views, Iceberg v3 compaction, or sub-second Platinum caching? If yes, materialize only the projected Gold columns.

## 5. Files in This Lesson & How to Run

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating `DataProduct` contracts (`50`-asset / `3`-group limits), chunking `ApprovalWorkflowService` `changeRequests`, comparing Star vs. OBT scan floors, and inspecting Data Vault & `RANGE<DATE>` SCD2 SQL |
| [`demo.sql`](./demo.sql) | Pure `us-central1` GoogleSQL building Star Schema (`fact_store_sales`, `dim_date`, `dim_item`), One Big Table (`obt_sales_serving` with `ARRAY<STRUCT<...>>`), Data Vault 2.0 (`hub_customer`, `sat_customer_tier`), and `RANGE<DATE>` temporal SCD2 join (`RANGE_CONTAINS` + `RANGE_INTERSECT`) |
| [`demo.py`](./demo.py) | CLI driver (`--print-plan`, `--sql-dry-run`, and live `LIVE-CORE` run) |
| [`exercise.sql`](./exercise.sql) / [`exercise.py`](./exercise.py) | Hands-on lab: build `plan_data_product_and_change_requests()` enforcing `50` assets, `3` `AccessGroups`, same-location check, `<= 250`-op batch chunking, and `90`-day TTL alerts (`exercise.py` raises `NotImplementedError`) |
| [`solution.sql`](./solution.sql) / [`solution.py`](./solution.py) | Complete reference solution with `RANGE_SESSIONIZE` temporal interval coalescing and full `DataProduct` + `changeRequests` validator |

```bash
# Run from the repository root:
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.3_hybrid_medallion_data_products_approvals_and_modeling/demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.3_hybrid_medallion_data_products_approvals_and_modeling/solution.py --print-plan
```

## 6. Hands-On Exercise Brief

1. In [`exercise.py`](./exercise.py), implement `plan_data_product_and_change_requests(product_location, assets, access_groups, metadata_operations, pending_age_days)` to validate: (a) `<= 50` assets and every asset location matches `product_location`; (b) `<= 3` `AccessGroups`; (c) deterministic batching of `metadata_operations` into chunks of `<= 250` with an idempotency key per chunk and explicit `transactional_rollback=False` marker; and (d) classifying pending `NEW` requests `>= 90` days as `EXPIRED` (and `>= 60` days as `EXPIRING_SOON`).
2. In [`exercise.sql`](./exercise.sql), build an as-of `RANGE<DATE>` point-in-time join pairing `fact_store_sales` with `customer_tier_scd2` plus a Gold `RANGE_INTERSECT` overlap audit query.

## Official Documentation References

- [Knowledge Catalog Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview)
- [Knowledge Catalog Metadata Change Workflows (`changeRequests`)](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [Knowledge Catalog Data Domains Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview)
- [Borderless Lakehouse Public Datasets (`tpc_ds_1g` Reference)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)
- [BigQuery Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
