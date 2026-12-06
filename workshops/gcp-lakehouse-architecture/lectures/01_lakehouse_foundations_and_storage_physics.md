# Lecture 01: Lakehouse Foundations and Storage Physics

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Paired Module:** [Module 01 — Lakehouse Foundations and Storage Physics](../01_lakehouse_foundations_and_storage_physics/README.md) (`01.1`–`01.4`, `LIVE-CORE`)
**Paired ADR:** [ADR 01 — Storage Formats, Cloud Storage Physics, and Dual-Location Topology](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md)
**Navigation:** [Lectures Hub](./README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Official References](../references/README.md)

## 🧠 Intuition First: Why Storage Physics Dominates Lakehouse Engineering

Imagine organizing a university research library. A **flat object store** works like a single warehouse room where every book carries its full aisle, shelf, and cabinet name printed as one long barcode string (`bronze/2026/06/part-0001.parquet`). Finding one book by barcode takes constant time, but renaming an entire aisle requires reprinting and rewriting every single book barcode in that aisle. A **hierarchical namespace** introduces physical directory cards so renaming an aisle updates one card atomically.

Now separate the **card catalog** (which tracks which edition of each table is current and who can open it) from the **bookshelves** (the immutable columnar Parquet or Capacitor files on disk). Classic data warehouses glued the card catalog, shelves, and reading room into one engine. Classic data lakes separated shelves and reading rooms, but dropped the ACID card catalog—causing half-written tables, inconsistent concurrent reads, and millions of tiny index-card files. A **modern Lakehouse** keeps open columnar files on durable object storage while introducing a transactional, snapshot-versioned metadata tree (such as Apache Iceberg) coordinated by a unified runtime catalog.

> **Math Intuition & Go Deeper:** Columnar encoding, vectorized scans, and file-size balance build directly on [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## 1. Official 2026 Lakehouse Naming and the Five GCP Archetypes

As of April 2026, Google Cloud unified BigLake under **Lakehouse** and BigLake Metastore under **Lakehouse runtime catalog**, while keeping technical API endpoints (`biglake.googleapis.com`), CLI commands (`gcloud biglake`), IAM roles (`roles/biglake.*`), and Terraform resource types (`google_biglake_iceberg_catalog`) unchanged. Similarly, Dataplex Universal Catalog became **Knowledge Catalog** (`dataplex.googleapis.com`), Dataproc Serverless became **Managed Service for Apache Spark**, Anywhere Cache became **Rapid Cache**, and Vertex AI became **Gemini Enterprise Agent Platform**.

Rather than forcing every workload onto a single storage engine, Google Cloud supports **five distinct Lakehouse table archetypes**. Each makes a different trade-off between single-engine throughput, open multi-engine write interoperability, credential vending, and managed storage features.

```mermaid
flowchart TB
    subgraph Catalog["Catalog Control Plane"]
        LRC["Lakehouse Runtime Catalog<br/>Apache Iceberg REST (P.C.N.T)"]
        BQC["BigQuery Catalog<br/>(Project.Dataset.Table)"]
        HVC["Lakehouse Hive Endpoint<br/>or Self-Managed Metadata"]
    end

    subgraph Storage["Backing Storage Plane"]
        COL["Colossus / Capacitor<br/>(BigQuery Managed Storage)"]
        GCS["Customer-Owned Cloud Storage<br/>(HNS + UBLA + Rapid Cache)"]
    end

    A1["1. BigQuery Native Table"] --> BQC --> COL
    A2["2. BQ Managed Iceberg Table"] --> BQC --> GCS
    A3["3. Lakehouse Iceberg REST Table"] --> LRC --> GCS
    A4["4. Custom Iceberg Catalog (Legacy)"] --> BQC
    A5["5. Delta Lake / External / Object Tables"] --> HVC --> GCS
```

| Archetype | Namespace Hierarchy | Backing Storage & Format | Read / Write Engines | Key Operational Advantage & Limit |
| :--- | :--- | :--- | :--- | :--- |
| **1. BigQuery Native Tables** | `Project.Dataset.Table` | Colossus / Capacitor (managed) | BigQuery R/W (GA); OSS read via Storage Read API / catalog link | Highest BigQuery tuning (clustering, search indexes, BI Engine, `PHYSICAL` compression, Time Travel); proprietary managed storage files |
| **2. Apache Iceberg Managed Tables in BigQuery** | `Project.Dataset.Table` | Customer GCS bucket; Parquet + Iceberg v2 snapshots | BigQuery full R/W (GA: DML, Storage Write API, CDC, masking); OSS read-only | BigQuery-first governance and streaming CDC with open Parquet files in your own GCS bucket; single-writer (BigQuery) model |
| **3. Lakehouse Iceberg REST Catalog** *(Recommended Open Default)* | `Project.Catalog.Namespace.Table` (`P.C.N.T`) | Customer GCS (`gs://` single-bucket or `bl://` multi-bucket); Iceberg v2 (GA) & v3 (Preview) | Spark, Flink, Trino R/W (GA); BigQuery Read (GA), DML & auto table mgmt (Preview) | True open multi-engine R/W, short-lived **credential vending**, regional REST endpoints, and cross-region Managed DR |
| **4. Custom Iceberg Catalog for BigQuery** *(Legacy)* | `Project.Dataset.Table` | Customer GCS (`gs://`); Iceberg via `BigQueryMetastoreCatalog` plugin | OSS Spark R/W; BigQuery Read | Keep only for existing deployments; lacks credential vending and Managed DR |
| **5. Delta Lake (Hive), Iceberg External & Object Tables** | `Project.Dataset.Table` or Hive Catalog | Customer GCS (`_delta_log/`, self-managed `metadata.json`, or raw unstructured blobs) | Spark R/W (Delta/Iceberg); BigQuery Read-Only (supports Delta UniForm, v3 DV reads, Object Tables) | Zero-copy read bridge for legacy Delta/Iceberg or unstructured PDFs/images; no BigQuery CDC or Storage Write API |

### Ecosystem Format and Platform Comparison

Architects regularly evaluate adjacent open table formats and legacy platform components alongside the five core archetypes:

- **Apache Hudi vs. Apache Iceberg vs. Delta Lake:** Apache Iceberg is the primary open multi-engine R/W target in Google Cloud Lakehouse (with REST catalog, credential vending, BigQuery DML, and v3 `.puffin` deletion vectors). Delta Lake is supported via Spark on the Lakehouse Hive catalog endpoint, BigQuery read-only external tables, Dataflow batch CDC (`DELTA_LAKE_CDC`), and zero-copy **Delta UniForm** Iceberg reads. Apache Hudi offers record-level indexing and timeline-based incremental upserts for existing Spark/Flink investments, but on Google Cloud requires Spark-side Hudi runtimes or conversion to Iceberg/BigQuery rather than native Lakehouse Iceberg REST catalog vending.
- **Legacy GCE Dataproc (YARN) vs. Managed Service for Apache Spark:** Self-managed Compute Engine YARN clusters require manual master sizing, OS patching, idle-cluster billing, and long-lived HDFS/shuffle tuning. Managed Service for Apache Spark removes cluster lifecycle management and pairs with Lightning Engine (Apache Gluten + Meta Velox) for serverless batch and interactive sessions; retain GCE Dataproc only for custom YARN daemons, specialized kernel modules, or unsupported component versions.
- **Operational Integration Boundaries:** Apigee and Application Integration orchestrate synchronous API mediation and SaaS triggers upstream rather than analytical table storage; OLTP DBA tuning (AlloyDB, Cloud SQL, Spanner) optimizes row-level transactions that feed the lakehouse via CDC or Zero-ETL `EXTERNAL_QUERY`; Data Agent Kit complements conversational developer tooling on top of BigQuery and Knowledge Catalog without replacing lakehouse storage physics.

### Regional Iceberg REST Endpoints and the Dual-Location Strategy

Lakehouse exposes both a global endpoint (`https://biglake.googleapis.com/iceberg/v1/restcatalog`) and single-region endpoints following `https://biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`. Single-region endpoints anchor metadata traffic and control-plane processing inside one Google Cloud region—including `us-central1` alongside peer regions in the Americas (`northamerica-northeast1`, `northamerica-northeast2`, `us-east1`, `us-east4`, `us-east5`, `us-south1`, `us-west1`, `us-west2`, `us-west3`, `us-west4`), Europe (`europe-west1`, `europe-west2`, `europe-west3`, `europe-west4`, `europe-west6`, `europe-west8`, `europe-west9`, `europe-west10`), Asia-Pacific (`asia-south1`, `asia-south2`), and the Middle East (`me-central2`). Consult [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) before provisioning in newer regions because regional availability expands over time.

This workshop adopts a strict **dual-location topology**:

1. **Writable Regional Spine (`us-central1`):** Every mutable bucket, Managed Folder, BigQuery dataset, Cloud Resource Connection, Iceberg REST catalog, DLP template, and Model Armor endpoint (`modelarmor.us-central1.rep.googleapis.com`) resides in `us-central1`. Co-location eliminates cross-region transfer fees and satisfies single-region engine requirements such as Datastream `blmtConfig` and Managed Spark.
2. **Read-Only Public Benchmarks (`US` multi-region):** Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) live in `US` behind the global Iceberg REST endpoint. Every request sends `x-goog-user-project` (billing the caller's project) and `X-Iceberg-Access-Delegation: vended-credentials`.

## 2. Cloud Storage Physics for Analytical Workloads

Cloud Storage serves as the durable substrate for Bronze landing zones, Apache Iceberg Parquet files, Delta logs, and unstructured Object Tables. Seven storage primitives govern correctness, latency, and cost:

1. **Hierarchical Namespace (HNS):** Enabled at bucket creation (`hierarchical_namespace { enabled = true }`), HNS introduces true directory objects alongside Uniform Bucket-Level Access (UBLA). Atomic `rename_folder` operations replace O(N) copy-and-delete sweeps in Spark/Hadoop staging jobs, and higher initial QPS quotas accelerate wide parallel reads and writes (for example, up to 8x initial QPS scaling compared with flat buckets on high-concurrency AI and analytics prefixes).
2. **Managed Folders:** Logical IAM boundaries attached to bucket prefixes (`bronze/`, `silver/`, `gold/`) that **require UBLA** and operate on **both flat and HNS-enabled buckets**. Managed Folders let teams assign distinct IAM roles per Medallion prefix inside one physical bucket—avoiding bucket sprawl without reverting to legacy object ACLs. Note that Iceberg REST Credential Vending goes even further by issuing short-lived, table-scoped storage tokens.
3. **Rapid Cache (formerly Anywhere Cache):** Zonal, SSD-backed read cache attached to a bucket in the same zone as compute workers (Managed Spark, Dataflow, GKE inference/training). When multi-region or high-fanout workloads repeatedly read hot Parquet row groups or ML epochs, Rapid Cache lowers tail read latency and removes inter-region data-read charges on cache hits.
4. **Autoclass:** Automatically transitions objects across Standard, Nearline, Coldline, and Archive storage classes based on access timestamps without retrieval penalties on auto-promoted reads. Avoid Autoclass on short-lived shuffle/staging prefixes or high-churn Iceberg working sets whose files expire within days; reserve it for raw archival landing prefixes with unpredictable read patterns.
5. **Bucket Lock (WORM Retention Policies):** Enforces Write-Once-Read-Many (WORM) compliance (`retention_policy` locked permanently, or per-object Object Retention Lock) so neither compromised pipelines nor privileged admins can overwrite or shorten retention on regulated Bronze audit evidence before expiry. Never apply a locked bucket-level WORM policy to a bucket hosting mutable Iceberg snapshots that require garbage collection or GDPR deletion!
6. **Dual-Region Storage with Turbo Replication:** Asynchronously replicates newly written objects across two paired regions within the same continent targeting a 15-minute RPO (`rpo = "ASYNC_TURBO"`), pairing naturally with Lakehouse Managed Disaster Recovery (covered in Module `02`). Standard single-region `us-central1` remains the cost-effective default when 15-minute cross-region RPO is not required.
7. **Storage Insights:** Generates automated BigQuery-queryable inventory reports and datasets spanning buckets, prefixes, object counts, sizes, and storage classes. Querying Storage Insights metadata in SQL detects orphan Iceberg Parquet files, uncompacted small-file hotspots, and stale staging directories without issuing costly `objects.list` scans across millions of keys.

## 3. BigQuery Capacitor, Storage Billing Economics, and Temporal `RANGE` SCD2

BigQuery Native Tables store data on **Colossus** (Google's distributed file system) using **Capacitor**, a self-optimizing columnar format. Unlike static Parquet files frozen at write time, Capacitor tracks column access patterns and applies dictionary encoding, run-length encoding (RLE), bit-packing, and cross-column sorting automatically, while also re-clustering blocks in the background with zero slot charge.

### Formula #1: `PHYSICAL` vs. `LOGICAL` Active Storage Billing Break-Even

BigQuery datasets choose either **`LOGICAL`** billing (charged on uncompressed logical bytes; Time Travel and 7-day Fail-Safe are included in the logical rate) or **`PHYSICAL`** billing (charged on compressed physical bytes on disk, roughly 2x the per-GiB logical rate—illustrative public reference `USD 0.04` vs. `USD 0.02` per GiB-month in `us-central1`—**including** compressed Time Travel and Fail-Safe bytes).

$$C_{\text{phys}} = \frac{L}{r} \cdot (1 + \tau_{\text{tt}} + \tau_{\text{fs}}) \cdot p_{\text{phys}}, \qquad r_{\text{be}} = \frac{p_{\text{phys}}}{p_{\text{log}}} \cdot (1 + \tau_{\text{tt}} + \tau_{\text{fs}})$$

Here $L$ is active logical volume (TiB), $r$ is compression ratio, $\tau_{\text{tt}}$ and $\tau_{\text{fs}}$ are Time Travel and Fail-Safe churn ratios relative to active physical bytes, and $p_{\text{phys}} / p_{\text{log}} \approx 2.0$. Choose `PHYSICAL` when $r > r_{\text{be}}$. On low-churn curated tables ($\tau_{\text{tt}} + \tau_{\text{fs}} = 0.10$), `PHYSICAL` wins whenever compression beats `2.2x` (Capacitor routinely reaches `4x`–`10x` on structured logs and JSON). On high-churn Bronze tables rewritten hourly ($\tau_{\text{tt}} + \tau_{\text{fs}} = 3.0$), $r_{\text{be}}$ surges to **`8.0x`**—causing `PHYSICAL` billing to spike far above `LOGICAL` (reproduced in **Break-It #1**)!

```python
import numpy as np

# Formula #1 break-even compression ratio (p_phys=0.04, p_log=0.02 USD/GiB-mo reference)
churn_ratios = np.array([0.10, 0.50, 1.50, 3.00])  # time_travel_ratio + fail_safe_ratio
breakeven_r = (0.04 / 0.02) * (1.0 + churn_ratios)
print("Break-even compression ratios:", np.round(breakeven_r, 2))  # [2.2, 3.0, 5.0, 8.0]
```

### Formula #5: BigQuery `10 MiB` Per-Referenced-Table Join Billing Floor

Under on-demand billing, BigQuery charges a minimum of **`10 MiB` (`10,485,760` bytes) per referenced table** in a query (illustrative reference `USD 6.25/TiB`):

$$B_{\text{billed}} = \sum_{i=1}^{k} \max(b_i, \ 10{,}485{,}760)$$

Joining five tiny `4 KiB` dimension tables bills `50 MiB` (`52,428,800` bytes) rather than `20 KiB`—which is exactly why `lakehouse_lab.config.MIN_BYTES_BILLED` enforces a `50 MiB` safety floor (`100 MiB` default cap) so legitimate multi-table workshop joins never trip an artificially tiny `1 MiB` byte limit.

```python
import numpy as np

# Formula #5: 10 MiB per-table floor on 3 tables (4 KiB, 64 KiB, 15 MiB)
actual = np.array([4_096, 65_536, 15 * 1024**2])
billed = np.maximum(actual, 10 * 1024**2).sum()
print(f"Actual: {actual.sum():,} B -> Billed: {billed:,} B")
```

### Native Temporal SCD Type 2 with `RANGE<DATE>`

Traditional Slowly Changing Dimension Type 2 (SCD2) schemas store separate `valid_from` and `valid_to` columns, inviting off-by-one boundary bugs (`<=` vs. `<`) and ugly sentinel dates (`9999-12-31`). GoogleSQL's native `RANGE<T>` type (`DATE`, `DATETIME`, or `TIMESTAMP`) encodes half-open intervals `[start, end)` with `NULL` representing unbounded endpoints.

- **`RANGE_INTERSECT(a, b)`** computes overlapping validity windows across two temporal tables (for example, joining a customer's tier interval with a regional pricing contract).
- **`RANGE_SESSIONIZE`** merges adjacent or overlapping intervals sharing a key (`option => 'MEETS'` merges contiguous `[2025-01-01, 2026-01-01)` and `[2026-01-01, 2026-12-31)` slices into one continuous span).
- **`GAP_FILL`** produces evenly spaced time buckets across sparse telemetry series using linear interpolation or last-observation-carried-forward (`LOCF`), ensuring downstream ML features never silently drop quiet hours.

### Break-It #1 Forensics: Dual-Location Join Crash and High-Churn `PHYSICAL` Spike

Two production failures routinely hit first-generation Google Cloud lakehouses:

1. **Cross-Location Join Error:** Running a BigQuery SQL query that joins a writable `us-central1` table (`project.lakehouse_catalog.medallion.gold_orders`) against a read-only `US` public Iceberg table (`biglake-public-nyc-taxi-iceberg.public_data.nyc_taxicab`) fails with a dataset-not-found-in-location error because BigQuery jobs execute strictly inside one location (`us-central1` OR `US`). Prevent this before submission via `lakehouse_lab.sql_guard.detect_cross_location_join()`, and fix it by isolating `US` public reads in `US`-scoped jobs or staging bounded extracts into `us-central1`.
2. **High-Churn `PHYSICAL` Storage Spike:** Flipping a staging dataset to `storage_billing_model = 'PHYSICAL'` when jobs run `CREATE OR REPLACE TABLE` or full-table `MERGE` every hour multiplies Time Travel (`7` days default, tunable down to `2` days) plus mandatory non-configurable `7`-day Fail-Safe physical bytes. Keep high-churn landing schemas on `LOGICAL` billing (as in `data/seed_lakehouse_tables.sql`) and restrict `PHYSICAL` billing to low-churn, well-compressed Silver and Gold schemas.

## 4. Apache Iceberg v2/v3 Internals, Table Options, Rules, Public Datasets, and Delta 4.0

An Apache Iceberg table avoids expensive object-store `LIST` calls by organizing every commit as an immutable four-layer metadata tree:

```mermaid
flowchart LR
    CAT["Lakehouse REST Catalog<br/>Atomic Pointer Swap"] --> MJ["metadata.json<br/>Schema, Partition Spec,<br/>Snapshot Log"]
    MJ --> ML["Manifest List (.avro)<br/>One Snapshot -> Many Manifests<br/>Partition Min/Max Stats"]
    ML --> MF["Manifest File (.avro)<br/>Data & Delete File Paths<br/>Column Min/Max & Null Counts"]
    MF --> DF["Parquet Data Files<br/>(ZSTD / Snappy, 256 MB target)"]
    MF --> DV["Iceberg v3 .puffin<br/>Binary Deletion Vectors<br/>(Roaring Bitmaps)"]
```

### Iceberg v2 vs. v3 and Formula #3 (CoW vs. MoR vs. v3 Binary Deletion Vectors)

Apache Iceberg v2 introduced **Merge-on-Read (MoR)** using Parquet/Avro positional and equality delete files alongside v1 **Copy-on-Write (CoW)**. Iceberg v3 upgrades point deletes to **`.puffin` binary deletion vectors** (compressed 64-bit Roaring bitmaps storing exact deleted row positions per data file, with at most one active deletion vector per data file per snapshot) and adds the semi-structured **`VARIANT`** type (binary-encoded shredded JSON), native **`geospatial`** (`geometry` / `geography`) types, default column values, and row lineage.

$$C_{\text{compact}} = (G_{\text{rewrite}} + G_{\text{del}}) \cdot c_{\text{gb}} \cdot f_{\text{small}}, \qquad f_{\text{small}} = \min\left(4.0, \ 1 + 0.1 \cdot \max\left(0, \ \frac{256}{s_{\text{mb}}} - 1\right)\right)$$

In **CoW**, updating a small fraction $u$ of scattered rows touches and rewrites a disproportionately large share of `256 MB` Parquet files (zero read-side merge overhead, heavy write amplification). In **v2 MoR**, engines emit positional/equality delete files (~`15%` of updated volume in our analytical model) that accumulate across commits and slow scans until compacted. In **v3 `.puffin` DV**, each bitmap shrinks delete metadata by roughly an order of magnitude (~`1.5%` of updated volume) and allows vectorized single-pass bitmask filtering during scans.

```python
import numpy as np

# Formula #3: Compare delete-file GB for 1,000 GB table with 5% random row updates
table_gb, u = 1000.0, 0.05
delete_gb = {"cow": 0.0, "mor": table_gb * u * 0.15, "v3_dv": table_gb * u * 0.015}
print("Delete-file GB by mode:", delete_gb)  # {'cow': 0.0, 'mor': 7.5, 'v3_dv': 0.75}
```

### Automatic Table Management (`table-options`) and Security Containment (`table-rules`)

Lakehouse manages Iceberg REST table maintenance declaratively via `table-options` (Preview):

- **`gcp.biglake.bigquery-dml.enabled`**: Enables BigQuery `INSERT`, `UPDATE`, `DELETE`, `MERGE`, and DDL on Iceberg tables created by open-source engines (default enabled on BigQuery-created tables).
- **`gcp.biglake.table-management.enabled`**: Automatically enables BigQuery DML and schedules background **snapshot expiration/GC** (`history.expire.max-snapshot-age-ms`, default `5` days / recommended max `7` days; `history.expire.min-snapshots-to-keep`, default `1`) plus **coalesce compaction** (rewriting data files when average size drops below `50%` of the `256 MB` target, forcibly triggered every `24` hours if eligible; background jobs appear in `INFORMATION_SCHEMA.JOBS`).
- **Four Critical Operational Limits:** (1) Only `zstd` (default) and `snappy` Parquet compression codecs are supported; (2) **snapshot expiration is skipped whenever Write-Audit-Publish (WAP) branches or tags exist** on the table; (3) **orphan files are NOT cleaned up automatically** (pair Storage Insights with controlled periodic cleanup); and (4) z-ordering or linear sort layouts are not guaranteed to survive background coalesce compaction.

Under **`table-rules`**, every Iceberg REST catalog table location must nest strictly beneath its parent namespace directory (`gs://{namespace_path}/.../{table_name}`), and Lakehouse automatically appends a random string suffix (`/{random_suffix}`) to prevent naming collisions and harden multi-tenant storage isolation. Registering pre-existing Iceberg metadata requires `biglake.tables.register` (`roles/biglake.admin`). Custom `write.data.path` overrides should be treated cautiously and validated empirically against your target catalog version before adoption, because strict namespace containment blocks paths escaping the parent namespace prefix.

### Read-Only `US` Public Datasets and the Spark `rest.auth.type` Split

Two read-only Borderless Lakehouse public dataset warehouses in `US` enable zero-setup testing:

- `gs://lakehouse-public-data` — exposes `22` namespaces including `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, and `geo_us_boundaries`.
- `gs://biglake-public-nyc-taxi-iceberg` — exposes `public_data.nyc_taxicab` and `public_data.nyc_taxicab_2021`.

Watch a subtle authentication property difference across Spark clients (`lakehouse_lab.catalog_ops.build_spark_iceberg_catalog_config()`): direct **`spark-sql`** CLI configurations (Iceberg `1.10+` shorthand) set `rest.auth.type = "google"`, whereas **`DataprocSparkSession`** configurations in Managed Service for Apache Spark set `rest.auth.type = "org.apache.iceberg.gcp.auth.GoogleAuthManager"`. Mixing the wrong value produces class-not-found or OAuth initialization failures at session startup.

### Break-It #2 Forensics: Small-File Planning Storms and Namespace-Escape Paths

Streaming writers and un-coalesced micro-batches routinely write hundreds of tiny `5 KB`–`100 KB` Parquet files per hour. Even if total data is small, every query pays per-file metadata parsing, Avro manifest expansion, GCS object-open round trips, and Parquet footer reads. In Lesson `01.4`, writing `64` tiny Parquet files versus `1` ZSTD-compacted Parquet file exposes measurable planning and open overhead locally, while `small_file_planning_curve()` projects how latency climbs from ~`15 ms` (single `256 MB` file) to over `18 seconds` at `100,000` tiny files—before scanning a single data byte.

The same lesson demonstrates `validate_table_rule_path()` rejecting sibling-bucket URIs and `..` parent-traversal strings before catalog submission.

### Delta Lake 4.0 UniForm and BigLake Object Tables

Organizations running Databricks or open-source Delta Lake alongside Google Cloud can enable **Delta Lake UniForm** (`delta.universalFormat.enabledFormats = 'iceberg'`) via `ALTER TABLE` without duplicating or rewriting Parquet data files; UniForm emits Iceberg metadata alongside `_delta_log/` (including Iceberg v3 deletion vectors, `VARIANT`, and row lineage on managed Delta UniForm v3 tables). For unstructured documents, images, audio, and video in Cloud Storage, **BigLake Object Tables** expose a read-only metadata index (`uri`, `generation`, `content_type`, `size`, `md5_hash`, `updated`) governed by a BigQuery Cloud Resource Connection—feeding multimodal AI and profiling workflows in Modules `04` and `10`.

## 5. Review Questions and Worked Answers

1. **Question:** A high-churn Bronze BigQuery dataset has `4.0x` Capacitor compression, a `7`-day Time Travel window producing `1.2x` active physical bytes, and `7`-day Fail-Safe adding another `1.2x`. Using illustrative `us-central1` reference rates (`USD 0.02` logical vs. `USD 0.04` physical per GiB-month), should this dataset use `LOGICAL` or `PHYSICAL` billing?
   **Answer:** Compute $r_{\text{be}} = (0.04 / 0.02) \times (1 + 1.2 + 1.2) = 2.0 \times 3.4 = 6.8\text{x}$. Because actual compression (`4.0x`) is below `6.8x`, **`LOGICAL`** is cheaper (`USD 20.48/TiB-mo` vs. `(1 / 4.0) * 3.4 * 40.96 = USD 34.82/TiB-mo`).

2. **Question:** You enabled `gcp.biglake.table-management.enabled = true` with a `5`-day snapshot age on an Iceberg REST table, yet `30`-day-old snapshots never expire and GCS storage keeps growing. Name the two most likely causes from `table-options` semantics.
   **Answer:** First, an active WAP **branch or tag** exists on the table, which causes automatic snapshot expiration to skip the table completely. Second, **orphan files** left behind by aborted writer tasks are never deleted by automatic table management and require separate Storage Insights identification and safe retention-window cleanup.

3. **Question:** Why does a query joining `my-proj.lakehouse_catalog.medallion.gold_orders` (`us-central1`) with `biglake-public-nyc-taxi-iceberg.public_data.nyc_taxicab` (`US`) fail in BigQuery, and how do you resolve it cleanly?
   **Answer:** BigQuery requires every table in a single SQL statement to reside in the same location (`us-central1` and `US` are incompatible execution locations). Keep public exploration queries scoped to `location="US"`, or copy/stage a bounded snapshot extract into a `us-central1` bucket or table before joining against writable regional data.

4. **Question:** Can you attach GCS Managed Folders to a flat (non-HNS) bucket, and what bucket setting is mandatory?
   **Answer:** Yes—Managed Folders work on **both flat and HNS-enabled buckets**, provided **Uniform Bucket-Level Access (UBLA)** is enabled.

## Official Documentation References

- [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs)
- [Lakehouse Key Concepts](https://docs.cloud.google.com/lakehouse/docs/key-concepts)
- [About Lakehouse Catalogs](https://docs.cloud.google.com/lakehouse/docs/about-lakehouse-catalogs)
- [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Configure Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Table Management and Security Rules](https://docs.cloud.google.com/lakehouse/docs/table-rules)
- [Use Iceberg v3 Binary Deletion Vectors](https://docs.cloud.google.com/lakehouse/docs/use-iceberg-v3-binary-deletion-vectors)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)
- [Apache Iceberg Puffin Specification](https://iceberg.apache.org/puffin-spec)
- [Delta Lake UniForm Documentation](https://docs.delta.io/delta-uniform)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
