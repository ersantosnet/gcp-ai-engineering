# Lesson 03.1 — Pure Physical Medallion & Zero-Copy Copy-on-Write (`CLONE`, Snapshots & Iceberg WAP)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Spine:** `us-central1` · **Break-It Lab:** None (foundation for Module `03`)
**Navigation:** [Module 03 README](../README.md) · [Lecture 03](../../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [ADR 03](../../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [SQL (`demo.sql`)](./demo.sql) · [Next: Lesson 03.2](../03.2_logical_medallion_domains_aspects_authorized_assets_and_rls/README.md)

## 🧠 Intuition First

Suppose a bank keeps a 10 TiB ledger of raw transactions. When QA engineers need to test a new revenue rule, or a nightly ETL pipeline wants to validate 50 million incoming rows before dashboards see them, duplicating all 10 TiB into a second bucket or dataset wastes money, time, and carbon—almost every byte is identical to yesterday.

**Pure Physical Medallion** builds completely separate vaults (separate Cloud Storage buckets, BigQuery datasets, or Lakehouse catalogs) for Bronze, Silver, and Gold. You pay for every duplicated byte, and in exchange you earn hard physical isolation: cryptographic **Write-Once-Read-Many (WORM)** retention via Cloud Storage Bucket Lock, independent Cloud KMS or EKM keys, separate VPC Service Controls perimeters, and per-dataset BigQuery billing models (`LOGICAL` for high-churn Bronze, `PHYSICAL` for compressed Silver/Gold).

**Copy-on-Write (CoW)** works like a Git branch for analytical tables. A **BigQuery Table Clone**, a **BigQuery Table Snapshot**, or an **Apache Iceberg Write-Audit-Publish (WAP) branch** writes only a tiny metadata pointer referencing existing immutable Capacitor blocks or Parquet files. Zero data bytes are copied at creation time. You pay incremental storage **only for blocks that diverge** after mutations occur—until you clean up or fast-forward the pointer.

> **Math Intuition & Go Deeper:** Explore amortization and distributed file layout fundamentals in [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

1. Design a **Pure Physical Medallion** in `us-central1` with immutable WORM Bronze (`Bucket Lock`), `LOGICAL`-billed Bronze ingestion, and `PHYSICAL`-billed curated tiers.
2. Provision **zero-copy BigQuery Table Clones** (`CREATE TABLE ... CLONE ...`) for writable QA sandboxes and **immutable Table Snapshots** (`CREATE SNAPSHOT TABLE ... CLONE ...`) for retention beyond the 7-day Time Travel window.
3. Implement the **Apache Iceberg Write-Audit-Publish (WAP)** branch/tag promotion workflow and guard against Lakehouse's **auto-GC branch/tag skip caveat** (`gcp.biglake.table-management.enabled`).
4. Quantify **Formula #2 (Medallion storage amplification factor)** deterministically with `lakehouse_lab.medallion_model` and NumPy to decide when physical copies outperform or underperform CoW and logical designs.

## Architecture: Physical Copies vs. Zero-Copy Copy-on-Write

```mermaid
flowchart LR
    subgraph Physical["Pure Physical Medallion (us-central1)"]
        B1["Bronze WORM Bucket<br/>(Bucket Lock + LOGICAL BQ)"] -->|"Full ETL Copy"| S1["Silver Dataset<br/>(PHYSICAL BQ)"]
        S1 -->|"Full ETL Copy"| G1["Gold Dataset<br/>(PHYSICAL BQ)"]
    end

    subgraph CoW["Zero-Copy CoW & Iceberg WAP"]
        Base["Immutable Base Blocks<br/>(Capacitor / GCS Parquet)"]
        Clone["BQ Table Clone<br/>(Writable Delta Blocks)"]
        Snap["BQ Table Snapshot<br/>(Read-Only > 7d Retention)"]
        Branch["Iceberg WAP Audit Branch<br/>(Write -> Audit -> Fast-Forward)"]
        GC["Auto Table Management GC<br/>(Runs ONLY after branch/tag drop)"]

        Base -.->|"0-Byte Pointer"| Clone
        Base -.->|"0-Byte Pointer"| Snap
        Base -.->|"metadata.json Branch"| Branch
        Branch -->|"Drop Audit Branch"| GC
    end
```

## 1. Pure Physical Medallion: When Duplication Earns Its Keep

Defaulting to three physical copies creates unnecessary cost, yet physical isolation remains mandatory for four production requirements:

| Requirement | Concrete GCP Control | Why Logical Views Alone Cannot Satisfy It |
| :--- | :--- | :--- |
| **Regulatory WORM Immutability** | Cloud Storage **Bucket Lock** retention policy on Bronze bucket | Views inherit deletions on base tables; Bucket Lock blocks deletion/overwrite cryptographically until retention expires |
| **Independent Key Custody** | Distinct Cloud KMS CMEK / Single-tenant HSM / Cloud EKM keys per tier | Rotating or revoking Bronze raw-PII keys must not invalidate aggregated, de-identified Gold reports |
| **Network Blast-Radius Isolation** | Separate VPC Service Controls perimeters across Bronze and Gold projects | Logical views inside one project share the same perimeter boundary |
| **Storage Billing Optimization** | `storage_billing_model = 'LOGICAL'` on Bronze; `'PHYSICAL'` on Silver/Gold | High-churn staging inside a `PHYSICAL` dataset multiplies billed Time Travel and Fail-Safe bytes |

Notice how [`data/seed_lakehouse_tables.sql`](../../data/seed_lakehouse_tables.sql) already applies this split in `us-central1`: `lakehouse_bronze` runs `LOGICAL` billing for raw ingestion (`orders_raw`), whereas `lakehouse_silver` and `lakehouse_gold` run `PHYSICAL` billing to capture Capacitor columnar compression.

## 2. Zero-Copy BigQuery Table Clones vs. Table Snapshots

Both primitives share immutable Capacitor storage blocks inside the same BigQuery location (`us-central1`) and bill **only delta bytes** that diverge from the base table:

| Feature | BigQuery Table Clone | BigQuery Table Snapshot |
| :--- | :--- | :--- |
| **DDL Syntax** | `CREATE TABLE dst CLONE src` | `CREATE SNAPSHOT TABLE snap CLONE src` |
| **Mutability** | **Writable** (independent `INSERT`/`UPDATE`/`DELETE`/`MERGE`) | **Read-only** (immutable compliance or pre-release backup) |
| **Point-in-Time Source** | Supports `FOR SYSTEM_TIME AS OF` (within Time Travel window) | Supports `FOR SYSTEM_TIME AS OF` (within Time Travel window) |
| **Retention Horizon** | Independent table lifecycle (`expiration_timestamp` optional) | Outlives the 7-day Time Travel limit (`expiration_timestamp` recommended) |
| **Storage Billing** | Zero initial bytes; pays only for mutated/deleted delta blocks + unshared base blocks if source is dropped | Zero initial bytes; pays only for delta blocks retained after base table changes or drops |
| **Ideal Medallion Use** | Writable Dev/QA sandboxes, schema-migration dry runs, destructive backfill testing | Month-end financial freeze, audit checkpoint, ML training dataset archive |

## 3. Apache Iceberg Write-Audit-Publish (WAP) & Auto-GC Caveat

On the **Lakehouse Iceberg REST catalog** (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`), every commit emits a new immutable `metadata.json` pointing to manifest lists and Parquet data files. WAP follows four steps (executed from Spark SQL / Managed Service for Apache Spark against the `P.C.N.T` catalog):

1. **Branch (Write isolation):** `ALTER TABLE lakehouse_catalog.medallion.gold_orders CREATE BRANCH audit_2026_06_01 RETAIN 1 DAYS;`
2. **Write to branch:** Write staged rows to `branch_audit_2026_06_01` without touching `main` readers.
3. **Audit:** Run row-count, null-rate, primary-key uniqueness, and financial-balance checks against the branch snapshot.
4. **Publish & Clean Up:** Call `CALL lakehouse_catalog.system.fast_forward('medallion.gold_orders', 'main', 'audit_2026_06_01');` and **immediately drop** the temporary audit branch (`ALTER TABLE ... DROP BRANCH audit_2026_06_01;`).

> [!WARNING]
> **Lakehouse `table-options` Auto-GC Caveat:** Enabling automatic table management (`gcp.biglake.table-management.enabled = 'true'`) automatically requires `gcp.biglake.bigquery-dml.enabled = 'true'` and enforces these documented rules:
> - **Snapshot expiration:** Defaults to `history.expire.max-snapshot-age-ms = 432000000` (`5` days; recommended maximum `7` days) and `history.expire.min-snapshots-to-keep = 1`.
> - **Coalesce compaction:** Merges files averaging below `50%` of the `256 MB` target size (forcibly triggered every `24` hours if eligible). Only `zstd` (default) and `snappy` Parquet compression codecs are supported; z-ordering or linear sort layouts are not guaranteed to be preserved after coalesce.
> - **Branch/Tag GC Skip:** **Automatic snapshot expiration is skipped completely whenever any Iceberg branch or tag exists on the table**, and orphan files are **not** cleaned up automatically. Always verify zero lingering temporary WAP branches before closing a release pipeline!

## 4. Formula #2 — Medallion Storage Amplification Factor

Given Bronze size $B$ (TiB), tier count $T$, fractional daily churn $c = p / 100$ (where $p$ is `daily_churn_pct`), retention horizon $R$ (days), and short Time Travel window $w = \min(R, 7)$, `lakehouse_lab.medallion_model.medallion_storage_amplification()` computes:

$$
A_{\text{physical}} = T + (T - 1) c w, \qquad A_{\text{cow}} = 1 + (T - 1) \min(1, 0.25 c \min(R, 30))
$$

$$
A_{\text{logical}} = 1.0, \qquad A_{\text{hybrid}} = 1 + 0.55 \max(T - 2, 1)(1 + 0.5 c w)
$$

Verify the formula directly in 5 lines of Python/NumPy:

```python
import numpy as np

B, T, c, R = 10.0, 3, 0.05, 30
w = min(R, 7)
amps = np.array([
    T + (T - 1) * c * w,                              # physical: 3.70x
    1.0 + (T - 1) * min(1.0, 0.25 * c * min(R, 30)),  # copy_on_write: 1.75x
    1.0,                                               # logical: 1.00x
    1.0 + 0.55 * max(T - 2, 1) * (1.0 + 0.5 * c * w), # hybrid: 1.64625x
])
print(np.round(B * amps, 2))  # [37.   17.5  10.   16.46] TiB
```

*Deterministic Analytical Model Disclosure:* Monthly storage figures produced by `compare_medallion_patterns()` multiply effective TiB by the dated public reference GCS Standard rate (`\$0.02/GiB-month`, i.e., `\$20.48/TiB-month`, snapshot in `lakehouse_lab/pricing.json`). They are deterministic planning estimates, not live Google Cloud billing exports.

| Pattern (`10 TiB` Bronze, `3` Tiers, `5%` Daily Churn, `30d` Retention) | Effective Storage (TiB) | Amplification Factor | Ref. Monthly Cost (`USD`) | Delta vs. Physical |
| :--- | :---: | :---: | :---: | :---: |
| **Pure Physical** | `37.00` | `3.70x` | `\$757.76` | Baseline |
| **Copy-on-Write** | `17.50` | `1.75x` | `\$358.40` | `-52.7%` |
| **Hybrid Default** | `16.46` | `1.65x` | `\$337.15` | `-55.5%` |
| **Pure Logical** | `10.00` | `1.00x` | `\$204.80` | `-73.0%` |

## 5. Files in This Lesson & How to Run

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook executing Formula #2 sweeps, `table-options` validation, WAP branch GC auditing, and guarded `us-central1` Clone/Snapshot queries |
| [`demo.sql`](./demo.sql) | Pure GoogleSQL creating `us-central1` Bronze base table, writable `CREATE TABLE ... CLONE`, immutable `CREATE SNAPSHOT TABLE ... CLONE`, delta mutation, comparison query, and cleanup |
| [`demo.py`](./demo.py) | CLI script (`--print-plan`, `--sql-dry-run`, or live `LIVE-CORE` execution with `50 MiB` floor & ledger tracking) |
| [`exercise.sql`](./exercise.sql) / [`exercise.py`](./exercise.py) | Hands-on lab: implement a 4-tier amplification check and WAP branch-GC readiness gate (`exercise.py` raises `NotImplementedError` until solved) |
| [`solution.sql`](./solution.sql) / [`solution.py`](./solution.py) | Complete reference solution with automated audit branch cleanup check and clone delta verification |

```bash
# Run from the repository root:
# 1. Inspect offline plan, Formula #2 numbers, and SQL guardrails (zero GCP credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.1_physical_medallion_and_zero_copy_cow_clones_wap/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run byte estimate (requires ADC + GOOGLE_CLOUD_PROJECT)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.1_physical_medallion_and_zero_copy_cow_clones_wap/demo.py --sql-dry-run

# 3. Verify reference solution offline plan
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.1_physical_medallion_and_zero_copy_cow_clones_wap/solution.py --print-plan
```

## 6. Hands-On Exercise Brief

Open [`exercise.py`](./exercise.py) and [`exercise.sql`](./exercise.sql):

1. In `exercise.py`, implement `audit_wap_and_amplification(bronze_tb, daily_churn_pct, retention_days, active_branches, active_tags)` to:
   - Compute 4-pattern amplification via `compare_medallion_patterns()`.
   - Validate a Lakehouse Iceberg `table-options` payload (`build_table_options_payload`) enforcing `zstd` compression and `5`-day snapshot expiration.
   - Return `auto_gc_eligible = (len(active_branches) == 0 and len(active_tags) == 0)` along with a remediation list naming every lingering branch or tag blocking automatic GC.
2. In `exercise.sql`, complete the writable QA clone mutation, 14-day expiring snapshot DDL, and delta-row verification `SELECT` in `us-central1`.

## Official Documentation References

- [Lakehouse Table Options & Automatic Table Management](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Lakehouse Manage Tables](https://docs.cloud.google.com/lakehouse/docs/manage-tables)
- [Lakehouse Tables Overview](https://docs.cloud.google.com/lakehouse/docs/lakehouse-tables)
- [BigQuery Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [BigQuery Create Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)
- [Apache Iceberg Branching and Tagging](https://iceberg.apache.org/docs/latest/branching/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
