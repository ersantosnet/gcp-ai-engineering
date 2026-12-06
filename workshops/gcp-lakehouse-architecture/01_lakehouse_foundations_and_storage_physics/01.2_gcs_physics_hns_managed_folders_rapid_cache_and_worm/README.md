# Lesson 01.2: Cloud Storage Physics — HNS, Managed Folders, Rapid Cache, and WORM

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 01 — Lakehouse Foundations and Storage Physics](../README.md) | **Lecture:** [Lecture 01](../../lectures/01_lakehouse_foundations_and_storage_physics.md) | **ADR:** [ADR 01](../../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | **Notebook:** [`demo.ipynb`](./demo.ipynb)

Open table formats such as Apache Iceberg and Delta Lake store every data file, manifest, and transaction log as immutable objects in Cloud Storage. When teams treat a bucket as a generic blob folder without tuning namespace semantics, IAM boundaries, zonal read caching, lifecycle transitions, immutability locks, replication RPO, and inventory telemetry, analytics workloads suffer slow directory renames, over-broad bucket permissions, surprise egress charges, and un-deletable snapshot bloat. This lesson pairs the seven Cloud Storage physics primitives with the Lakehouse runtime catalog lifecycle that sits directly above your bucket.

## 🧠 Intuition First

Picture a high-throughput fulfillment center where robotic pickers read thousands of pallets per second:

- **Flat Namespace vs. Hierarchical Namespace (HNS):** In a flat warehouse, "moving aisle 4 to aisle 9" means lifting every single box in aisle 4, printing a brand-new barcode label (`aisle9/box-001`), and throwing away the old box—taking $O(N)$ work for $N$ objects. With **HNS**, aisles are real metadata records, so renaming a directory swaps one pointer atomically in $O(1)$ metadata time and raises initial parallel QPS ceilings.
- **Managed Folders:** Glass security doors placed around `bronze/`, `silver/`, and `gold/` prefixes inside the same building—requiring electronic badge access (**Uniform Bucket-Level Access / UBLA**), and working cleanly inside **both flat and HNS buildings**.
- **Rapid Cache (formerly Anywhere Cache):** A fast, zonal SSD staging bench parked directly beside the assembly line. Hot Parquet files read 20 times during a dashboard surge or ML training epoch are fetched once from the main warehouse and served locally from SSD thereafter.
- **Bucket Lock (WORM):** Pouring concrete over a vault door until a legal retention clock hits zero. That concrete guarantees regulatory audit integrity for raw immutable filings, yet pouring concrete over an active Iceberg working bucket stops snapshot garbage collection and GDPR erasure cold.

> **Math Intuition & Go Deeper:** Parallel QPS scaling, read-amortization break-even, and partition file sizing connect directly to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Seven Cloud Storage Primitives for Lakehouse Engineering

```mermaid
flowchart TB
    subgraph ActiveBucket["Active Lakehouse Bucket (us-central1 · HNS + UBLA + Enforced PAP)"]
        B["Managed Folder: bronze/<br/>Raw Event Landing"]
        S["Managed Folder: silver/<br/>Iceberg v2/v3 ZSTD Parquet"]
        G["Managed Folder: gold/<br/>Certified P.C.N.T Data Products"]
        RC["Rapid Cache (Zonal SSD)<br/>Hot Repeated Reads"]
        SI["Storage Insights<br/>SQL Inventory -> BigQuery"]
    end

    subgraph ArchiveBucket["Dedicated Compliance Archive Bucket"]
        WORM["Bucket Lock (WORM)<br/>+ Autoclass Tiering"]
    end

    subgraph DRTier["Optional Cross-Region DR Bucket"]
        TURBO["Dual-Region Bucket<br/>Turbo Replication (15-min RPO)"]
    end

    CAT["Lakehouse Runtime Catalog<br/>(gs:// single or bl:// multi-bucket)"] --> S
    CAT --> G
    S --> RC
    G --> RC
    ActiveBucket --> SI
    B -.->|"Immutable Audit Copy"| WORM
    G -.->|"High-RPO Regulated Tier"| TURBO
```

### Feature Physics, Prerequisites, and Production Guardrails

| Cloud Storage Feature | Core Prerequisite | Flat vs. HNS Support | Primary Lakehouse Benefit | Anti-Pattern to Avoid |
| :--- | :--- | :---: | :--- | :--- |
| **Hierarchical Namespace (HNS)** | **UBLA mandatory**; must be set at **bucket creation** | HNS only (immutable flag) | Atomic $O(1)$ directory renames (`rename_folder`); substantially higher initial read/write QPS ceilings for Spark, Dataflow, and ML | Expecting to toggle HNS onto an existing populated flat bucket in place |
| **Managed Folders** | **UBLA mandatory** (`uniform_bucket_level_access = true`) | **Both flat & HNS** | Prefix-scoped IAM (`bronze/`, `silver/`, `gold/`) inside a single physical bucket without bucket sprawl or legacy object ACLs | Using legacy fine-grained per-object ACLs or relying only on bucket-wide `roles/storage.objectAdmin` |
| **Rapid Cache** *(formerly Anywhere Cache)* | Zonal deployment matched to compute zone; TTL configured | Both flat & HNS | Zonal SSD-backed read cache slashing tail latency and avoiding inter-region read charges on repeated hot Parquet or ML epochs | Enabling on write-once, read-once Bronze staging logs where ingest fee adds cost without cache hits |
| **Autoclass** | Bucket-level enablement; compatible storage rules | Both flat & HNS | Automatic transitions across Standard, Nearline, Coldline, and Archive based on access recency with no retrieval fees on auto-promotions | Attaching to high-churn Iceberg working prefixes or Spark shuffle dirs whose objects expire in days |
| **Bucket Lock (WORM)** | Retention policy (`retention_period`) explicitly locked (irreversible) | Both flat & HNS | Tamper-proof compliance immutability preventing overwrite, deletion, or retention shortening (also available per-object via Object Retention Lock) | **Locking a bucket hosting mutable Iceberg catalogs**—blocks snapshot GC, compaction cleanup, and GDPR erasure |
| **Dual-Region + Turbo Replication** | Dual-region location pair on same continent; `rpo = "ASYNC_TURBO"` | Both flat & HNS | Targets a **15-minute RPO** for asynchronous cross-region object replication; pairs with Lakehouse Managed Disaster Recovery (Module `02`) | Paying dual-region + Turbo Replication fees on ephemeral dev sandboxes or easily recomputed Silver tables |
| **Storage Insights** | Inventory report config or linked BigQuery dataset | Both flat & HNS | Automated SQL-queryable object catalog (`size`, `storage_class`, `updated`, `name`) exposing small-file hotspots and orphan Iceberg files | Running recursive `objects.list` API sweeps across tens of millions of objects in Python scripts |

### Managed Folders vs. Iceberg Credential Vending

Managed Folders and Iceberg REST **Credential Vending** solve complementary layers of least privilege:

1. **Managed Folders** govern raw file-level drops, unstructured landing prefixes (`bronze/invoices/`), and staging areas accessed directly by ingestion service accounts (`google_storage_managed_folder` in `infra/main.tf`). Because UBLA is mandatory and Managed Folders support both flat and HNS buckets, existing flat buckets can adopt prefix-scoped IAM immediately before migrating to HNS.
2. **Iceberg Credential Vending** operates at the **table** boundary inside the Lakehouse runtime catalog (covered deeply in Module `02`), issuing short-lived, path-downscoped tokens so Spark, Flink, and Trino readers require **zero** direct bucket or folder IAM grants on Iceberg tables.

## Operational Sizing Formula: Rapid Cache Monthly Read Break-Even

Before attaching a zonal **Rapid Cache** to a hot analytical bucket, compare the incremental monthly cache cost (steady-state cached capacity $V_{\text{hot}}$ at $p_{\text{cache}}$ plus monthly cache fills $V_{\text{ingest}}$ at $p_{\text{ingest}}$) against avoided inter-region read or transfer fees ($V_{\text{hits}} \cdot p_{\text{read}}$, where $V_{\text{hits}} = h \cdot R_{\text{mo}}$ for hit rate $h$ and monthly read volume $R_{\text{mo}}$):

$$N_{\text{reuse}} = \frac{p_{\text{cache}} + p_{\text{ingest}}}{p_{\text{read}}}$$

Using illustrative public reference values from `lakehouse_lab/pricing.json` (`p_cache = USD 0.045/GiB-mo`, `p_ingest = USD 0.010/GiB`, `p_read = USD 0.020/GiB` inter-region transfer), a hot cached working set breaks even on transfer cost alone once read roughly **`2.75` times per month**—before counting Spark/GKE worker-time savings from lower read latency!

```python
import numpy as np

# Illustrative pricing.json reference rates (USD per GiB)
p_cache, p_ingest, p_read = 0.045, 0.010, 0.020
breakeven_reads = (p_cache + p_ingest) / p_read
hot_gib = 1024.0
for reads in (1, 3, 10, 25):
    cache_usd = hot_gib * (p_cache + p_ingest)
    uncached_usd = hot_gib * reads * p_read
    print(f"reads={reads:2d}/mo | cache=USD {cache_usd:6.2f} | uncached=USD {uncached_usd:6.2f}")
print(f"Transfer-only break-even reuse: {breakeven_reads:.2f} reads/month")
```

> [!TIP]
> Single-region co-location (keeping compute in `us-central1` alongside a `us-central1` HNS bucket) already eliminates inter-region network read charges (`p_read = USD 0`). In a co-located single region, justify Rapid Cache by measuring **zonal SSD latency reduction and GPU/CPU slot utilization gains** on high-fanout repeated reads.

## Storage Tier Selection Matrix (Illustrative `us-central1` Reference Rates)

The table summarizes the illustrative reference snapshot in `lakehouse_lab/pricing.json` (`as_of: 2026-11-26`); always verify live Google Cloud Storage pricing before budgeting production workloads.

| GCS Storage Class | Illustrative Rate (`USD/GiB-mo`) | Min Storage Duration | Ideal Lakehouse Role |
| :--- | :---: | :---: | :--- |
| **Standard** | `0.0200` | None | Active Bronze, Silver, Gold Iceberg & Delta working sets |
| **Nearline** | `0.0100` | `30` days | Quarterly backfills & warm compliance snapshots |
| **Coldline** | `0.0040` | `90` days | Annual regulatory audit partitions & DR archives |
| **Archive** | `0.0012` | `365` days | Multi-year WORM-locked legal hold archives |

## Lakehouse Runtime Catalog Lifecycle Over Cloud Storage

Once your `us-central1` HNS + UBLA bucket exists (`gs://<project>-lakehouse-ws`), manage the backing Lakehouse Iceberg REST catalog cleanly through the documented CLI/REST lifecycle (all resource types inherit caller billing and IAM hygiene):

```bash
# Create an Iceberg REST catalog backed by your single-region us-central1 bucket
gcloud biglake iceberg catalogs create lakehouse_catalog \
  --catalog-type=gcs-bucket \
  --location=us-central1

# Inspect catalog configuration, warehouse binding, and credential mode
gcloud biglake iceberg catalogs describe lakehouse_catalog --location=us-central1

# List active catalogs in your project / region
gcloud biglake iceberg catalogs list --location=us-central1

# Update mutable catalog metadata (for example credential vending mode)
gcloud biglake iceberg catalogs update lakehouse_catalog --location=us-central1

# Delete an empty catalog after dropping child tables and namespaces
gcloud biglake iceberg catalogs delete lakehouse_catalog --location=us-central1
```

Notice that `infra/main.tf` already creates the `us-central1` HNS + UBLA + `public_access_prevention = "enforced"` bucket and `bronze/`, `silver/`, and `gold/` Managed Folders, while `infra/bootstrap_lakehouse.py` and `lakehouse_lab/ledger.py` track non-Terraform catalog resources for clean reverse-order teardown.

## Hands-On Artifacts and Verification Commands

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook: inspect live `us-central1` bucket HNS/UBLA/PAP metadata (when ADC present), compute GCS storage-class & Rapid Cache break-even curves, plot tier costs, and audit synthetic Storage Insights rows with Pandas/SQL |
| [`demo.py`](./demo.py) | CLI modeling Rapid Cache break-even, validating WORM/Iceberg bucket separation rules, and inspecting the live workshop GCS bucket's HNS, UBLA, PAP, and retention settings |
| [`demo.sql`](./demo.sql) | Storage Insights-style BigQuery SQL classifying prefix object sizes (`< 128 MiB` small-file candidates), storage classes, and candidate orphan Parquet objects in `${BQ_REGION}` |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Implement `validate_bucket_design()` catching WORM-on-Iceberg, Autoclass-on-shuffle, and missing-UBLA-for-Managed-Folders bugs; author a small-file prefix audit query |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Complete verified reference implementations |

```bash
uv run python demo.py --print-plan
uv run python solution.py --print-plan
uv run python exercise.py  # Raises NotImplementedError until implemented
uv run python demo.py --sql-dry-run
```

## Official Documentation References

- [Create a Lakehouse Catalog](https://docs.cloud.google.com/lakehouse/docs/create-catalog)
- [Get Catalog Details](https://docs.cloud.google.com/lakehouse/docs/get-catalog-details)
- [Update a Lakehouse Catalog](https://docs.cloud.google.com/lakehouse/docs/update-catalog)
- [Delete a Lakehouse Catalog](https://docs.cloud.google.com/lakehouse/docs/delete-catalog)
- [Manage Lakehouse Catalogs](https://docs.cloud.google.com/lakehouse/docs/manage-catalogs)
- [Manage Lakehouse Catalog Resources](https://docs.cloud.google.com/lakehouse/docs/manage-lakehouse-catalog-resources)
- [Cloud Storage Pricing](https://cloud.google.com/storage/pricing)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
