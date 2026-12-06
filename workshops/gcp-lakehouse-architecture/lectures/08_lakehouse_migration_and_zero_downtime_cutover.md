# Lecture 08 — Lakehouse Migration & Zero-Downtime Cutover

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Companion Module:** [Module 08 Index](../08_lakehouse_migration_and_zero_downtime_cutover/README.md) · **ADR:** [ADR 08 — Zero-Downtime CDC Migration & Cutover](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) · **Lectures Hub:** [All Lectures](./README.md)

Enterprise data platform migrations rarely fail on raw network throughput; they fail on silent semantic drift, forgotten object deletions, unapplied schema changes, mismatched IAM semantics, and premature cutovers lacking a tested rollback path. This lecture develops a rigorous, L100-to-L400 engineering framework for migrating from cloud data warehouses (Snowflake, Amazon Redshift, Teradata), external lakehouses (Databricks on AWS/GCP/Azure, AWS Glue/S3, Microsoft Fabric OneLake), and on-premises Hadoop/HDFS/Hive/Cloudera estates onto a governed, co-located **`us-central1` Google Cloud Lakehouse** without freezing production consumers.

---

## 1. Strategic Posture: Federate First, Migrate Selectively

Before moving a single terabyte, apply Dimension `5` (*Sharing & Borderless Access*) from the workshop's Seven-Dimension Architectural Spine. Migration is not binary; every table belongs in one of four operational tiers:

| Pattern | Mechanism on Google Cloud | Storage Duplication | Operational Latency | Best-Fit Workload |
| :--- | :--- | :---: | :--- | :--- |
| **Pure Logical (Borderless Federate)** | BigQuery Cross-Cloud Connections (GA) + Lakehouse Federated Catalogs (Iceberg REST & Delta Sharing) | `0x` | Remote scan + Lakehouse cache | Cold/warm reference tables, regulatory-pinned data, low scan-to-size ratio |
| **Copy-on-Write / In-Place Register** | `register-table` (Iceberg metadata pointer) or Beam YAML `IcebergAddFiles` over existing GCS Parquet | `1.0x` (zero file rewrite) | Metadata commit (`seconds`) | Existing GCS Iceberg or Parquet assets adopting the Lakehouse runtime catalog |
| **Zero-Downtime Incremental CDC** | Dataflow `Managed.ICEBERG_CDC`, scheduled `Managed.DELTA_LAKE_CDC`, Datastream, or event-driven STS | `1.0x` source + `1.0x` target during dual-run | Seconds (streaming) to minutes (scheduled batch) | Active production tables with SLAs prohibiting multi-hour freeze windows |
| **Bulk Physical Replatform** | Storage Transfer Service (`tsop-agent` / agentless), BigQuery DTS & Cross-Cloud Transfer, `CopyFilesToGCS` | `1.0x` target after decommissioning | Hours to days (one-time seed) | Decommissioning on-premises Hadoop/HDFS, Teradata, Redshift, or high-egress S3 tables |

The economic boundary between keeping a table federated versus replicating it into Cloud Storage is governed by **Formula `#4`**, modeled deterministically in `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven()`:

$$h^{*} = \max\left(0, \min\left(1, 1 - \frac{C_{\text{rep}}}{S_{\text{month}} \cdot r_{\text{egress}}}\right)\right)$$

Here $h^{*}$ is the break-even Lakehouse cache hit rate, $S_{\text{month}}$ is monthly remote data scanned (TiB), $r_{\text{egress}}$ is the per-TiB egress rate (internet vs. Cross-Cloud Interconnect), and $C_{\text{rep}}$ is the monthly replicated cost (Cloud Storage Standard footprint plus incremental monthly CDC transfer). Whenever observed cache hit rate stays below $h^{*}$, moving the table to Google Cloud pays back quickly; whenever Lakehouse caching absorbs more than $h^{*}$ of repeated scans, borderless federation saves money and eliminates dual-run engineering.

---

## 2. Stage 1 — Workload Assessment, SQL Translation & Parity Engineering (`08.1`)

### 2.1 Four-Axis Migration Assessment

Start with query history, catalog lineage, and storage telemetry rather than table counts alone. Score every candidate workload along four measurable axes:

1. **Data Gravity & Egress Intensity:** Total size (TiB), daily mutation rate (`INSERT`/`UPDATE`/`DELETE` %), monthly bytes scanned, file-size distribution (flagging sub-`10 MiB` small-file sprawl), and active partition retention.
2. **Dialect & Procedural Complexity:** Pure ANSI SQL translates cleanly, whereas proprietary procedural blocks (`PL/SQL`, Teradata `BTEQ`, Redshift Python UDFs, Snowflake JavaScript/Snowpark stored procedures, Databricks `dbutils` notebooks, Hive `SerDe` JARs) drive manual remediation hours.
3. **Consumer Fan-Out & SLA Tightness:** Number of downstream BI dashboards, external shares, ML feature pipelines, and regulatory reporting cutoffs.
4. **Governance & Security Surface:** Row-level filters, dynamic data masking, column policy tags, Apache Ranger policies, HDFS ACLs, CMEK/EKM keys, and VPC Service Controls boundaries.

Group workloads into **migration waves** from lowest blast radius to highest:
- **Wave 0 (Foundation):** Org hierarchy, `us-central1` GCS HNS+UBLA buckets, Lakehouse Iceberg REST catalog, KMS, VPC-SC Dry-Run, IAM groups, and Knowledge Catalog domains.
- **Wave 1 (Read-Only Analytical Marts):** Append-only historical tables and low-churn dashboards to prove tooling, network throughput, and parity pipelines.
- **Wave 2 (High-Value Core Pipelines):** Active Medallion Bronze/Silver/Gold tables running continuous CDC and dual-run shadow validation.
- **Wave 3 (Mission-Critical & Decommission):** Financial close, external sharing, operational reverse-ETL, and legacy cluster shutdown.

### 2.2 Batch vs. Interactive SQL Translation & Migration MCP Awareness

BigQuery Migration Service provides two complementary translation engines targeting GoogleSQL (supporting Databricks Spark SQL, Snowflake, Apache Hive, Amazon Redshift, Teradata, Oracle, Netezza, and Vertica):

- **Batch SQL Translator:** Converts thousands of DDL, DML, and script files stored in a Cloud Storage bucket in parallel, accepting optional **metadata ZIPs** (catalog DDL dumps so column types resolve accurately without guessing) and **YAML translation configuration files** (object-name mapping rules, default database/schema mappings, UDF stubs, and SQL-dialect overrides). Always run the translator with metadata dumps first—type ambiguity on `DATE` vs. `TIMESTAMP` vs. `STRING` and `NUMBER(38,0)` vs. `NUMERIC`/`BIGNUMERIC` accounts for most post-translation errors.
- **Interactive SQL Translator:** Provides instant side-by-side translation inside BigQuery Studio for ad-hoc analyst queries, debugging edge cases, and iterating on custom YAML mapping rules before scaling back to batch runs.
- **Migration MCP & Agentic Acceleration:** Teams running modern developer workflows increasingly pair the deterministic SQL Translator with Model Context Protocol (MCP) tools (for schema inspection, BigQuery dry-run feedback loops, and Knowledge Catalog context retrieval) so an agent validates translated SQL via `$0` BigQuery dry-runs (`maximum_bytes_billed` guarded) and flags semantic discrepancies—never letting an LLM bypass automated parity gates.

Common cross-dialect semantic traps that compile cleanly yet return wrong answers:

| Source Dialect | Source Idiom | GoogleSQL Equivalent | Silent Semantic Trap |
| :--- | :--- | :--- | :--- |
| **Snowflake** | `NUMBER(38, 10)` | `BIGNUMERIC` | `NUMERIC` caps at 38 digits with fixed scale `9`; casting to `FLOAT64` silently loses pennies in financial sums |
| **Snowflake** | `VARIANT` (`col:a.b::STRING`) | `JSON` (`JSON_VALUE(col, '$.a.b')`) | SQL `NULL` vs. JSON `null` behaves differently under `IS NULL` and equality predicates |
| **Databricks / Spark** | `RLIKE`, `COLLECT_SET`, `explode` | `REGEXP_CONTAINS`, `ARRAY_AGG(DISTINCT ...)`, `UNNEST` | `UNNEST` in `FROM` drops rows whose array is empty or `NULL` unless written as `LEFT JOIN UNNEST(...)` |
| **Apache Hive** | `NVL`, `FROM_UNIXTIME`, `LATERAL VIEW` | `COALESCE`, `TIMESTAMP_SECONDS`, `CROSS/LEFT JOIN UNNEST` | Hive string-to-number coercion returns `NULL` instead of throwing; use `SAFE_CAST` when preserving legacy leniency |
| **Amazon Redshift** | `DISTKEY` / `SORTKEY`, `NVL2`, `DATEDIFF` | `PARTITION BY` / `CLUSTER BY`, `IF(x IS NOT NULL, a, b)`, `DATE_DIFF` | Redshift `DATEDIFF(unit, start, end)` reverses argument order relative to GoogleSQL `DATE_DIFF(end, start, unit)` |
| **Teradata** | `QUALIFY ROW_NUMBER()`, `ZEROIFNULL`, `SEL` | `QUALIFY ROW_NUMBER()`, `COALESCE(x, 0)`, `SELECT` | Teradata integer division truncates toward zero while GoogleSQL `/` returns `FLOAT64` (use `DIV(a, b)`) |

### 2.3 Four-Tier Cryptographic & Statistical Parity Validation

Row-count checks catch catastrophic truncations but miss flipped signs, truncated decimals, timezone shifts, and corrupted UTF-8 strings. Enforce a four-tier parity pyramid before approving any table for cutover:

```mermaid
flowchart TB
    T1["Tier 1: Schema & Metadata Parity<br/>(Column names, canonical types, nullability, partition granularity)"]
    T2["Tier 2: Volume & Cardinality Parity<br/>(Total rows, NULL counts per column, DISTINCT primary keys)"]
    T3["Tier 3: Numeric & Temporal Aggregate Parity<br/>(SUM / MIN / MAX / AVG with fixed NUMERIC scale & UTC normalization)"]
    T4["Tier 4: Order-Independent Row Hash Parity<br/>(BIT_XOR(FARM_FINGERPRINT(canonical_row)) per partition + diff PK extraction)"]

    T1 --> T2 --> T3 --> T4
```

Why `BIT_XOR(FARM_FINGERPRINT(canonical_row))` works cleanly at petabyte scale:
- XOR is **commutative and associative**, so distributed workers hash partitions in arbitrary order and combine partial 64-bit digests without a global `ORDER BY` shuffle.
- Canonicalize every column before hashing: normalize `TIMESTAMP` to UTC ISO-8601 at microsecond precision, cast decimals to canonical fixed scale (`FORMAT('%.4f', ...)` or exact `CAST(x AS STRING)` on `NUMERIC`), distinguish `NULL` from empty string using a sentinel token (such as `'<NULL>'`), and delimit columns unambiguously (such as `TO_JSON_STRING(STRUCT(...))`).
- Pair `BIT_XOR` with `COUNT(*)` and `SUM(MOD(ABS(h), ...))` or `SUM(CAST(h AS BIGNUMERIC))` because two identical duplicate rows cancel under pure XOR (`a XOR a = 0`)! Combining `(COUNT(*), BIT_XOR(h), SUM(CAST(h AS BIGNUMERIC)))` detects both duplicate-row injection and single-bit value corruption in a single streaming pass.
- **Billing floor awareness:** BigQuery bills a minimum of `10 MiB` (`10,485,760` bytes) per referenced table on on-demand pricing (Formula `#5`). Running 500 tiny per-column parity queries against 200 small lookup tables bills `100,000 * 10 MiB = ~976 GiB` even when total raw data is `50 MiB`. Consolidate all column metrics per table into a **single pass** query and verify `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor).

---

## 3. Stage 2 — Zero-Downtime CDC, Beam YAML & In-Place Registration (`08.2`)

Google Cloud Lakehouse exposes a graduated ladder of ingestion mechanisms—from zero-data-movement metadata pointers up to continuous row-level CDC pipelines.

### 3.1 Choosing the Right Table Onboarding Path

| Mechanism | Source Format & Location | Moves/Rewrites Data? | Modes | Official Guide |
| :--- | :--- | :---: | :---: | :--- |
| **`register-table`** | Existing Iceberg `metadata.json` in GCS | **No** (metadata pointer only) | One-shot API/CLI | [Register a table](https://docs.cloud.google.com/lakehouse/docs/register-table) |
| **Job Builder: `IcebergAddFiles`** | Apache Parquet in GCS (or S3/Azure via `CopyFilesToGCS`) | **No** on GCS; **Yes** from S3/Azure | Batch only | [Import Parquet tables](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables) |
| **Job Builder: External IRC** | External Iceberg REST Catalog (IRC) | **Yes** (reads IRC -> writes Lakehouse) | Batch & Streaming | [Import Iceberg tables](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables) |
| **Job Builder: `ReadFromDeltaLake`** | Delta Lake (`_delta_log/` + Parquet) in GCS | **No** rewrite on GCS import blueprint; schema auto-created for new tables | Batch only | [Import Delta Lake tables](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables) |
| **Dataflow `Managed.ICEBERG_CDC`** | Iceberg table (GCS, IRC, or metastore) | **Yes** (incremental deltas) | Batch & Streaming | [Migrate Iceberg CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc) |
| **Dataflow `Managed.DELTA_LAKE_CDC`** | Delta Lake with CDF in **GCS (`gs://`) only** | **Yes** (incremental CDF deltas) | **Batch only** (scheduled) | [Migrate Delta Lake CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc) |

### 3.2 Metadata-Only `register-table` & Security Rules

When an Apache Iceberg table already lives in a `us-central1` Cloud Storage bucket with a valid `vN.metadata.json` file, `register-table` attaches it to the Lakehouse runtime catalog in seconds without touching Parquet data files:

```bash
gcloud biglake iceberg tables register orders_migrated \
  --catalog=lakehouse_catalog \
  --namespace=medallion \
  --metadata-location="gs://my-project-id-lakehouse-ws/medallion/orders_migrated/metadata/00012-abc.metadata.json"
```

Or via REST `POST` to `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog/v1/projects/PROJECT_ID/catalogs/CATALOG_ID/namespaces/NAMESPACE_NAME/register` with `x-goog-user-project: PROJECT_ID`. Operational requirements:
- Caller needs `biglake.tables.register` (restricted to **`roles/biglake.admin`**) plus **`roles/storage.admin`** on the target Cloud Storage bucket (both single-bucket and multi-bucket catalogs).
- Pass `--overwrite` only when intentionally replacing a stale catalog pointer during a controlled cutover—never from an uncoordinated concurrent job, or an older `metadata.json` can revert committed snapshots.
- Respect Lakehouse table security rules: keep table paths nested inside their parent namespace prefix (`gs://{namespace_path}/.../{table_name}`).

### 3.3 Dataflow Job Builder & Apache Beam YAML (`IcebergAddFiles` vs. `CopyFilesToGCS`)

Dataflow Job Builder serializes visual blueprints directly to **Apache Beam YAML** deployable via `gcloud dataflow yaml run <job-name> --region=us-central1 --yaml-pipeline-file=beam_pipeline.yaml`. For legacy Parquet migration:
- **Files already in Cloud Storage (`gs://`):** Chain `CreateGlobalInput` (`reshuffle: true`, `elements` glob list) directly into **`IcebergAddFiles`**. Dataflow inspects Parquet footers in parallel and commits Iceberg manifest entries pointing to the original GCS objects—zero data copy, zero Parquet re-encoding, and fast completion across terabytes.
- **Files in Amazon S3 or Azure Blob Storage:** Insert **`CopyFilesToGCS`** (configured with `gcs_file_path` and `S3Options` or `AzureOptions`, using Secret Manager or Workload Identity Federation rather than static committed keys) ahead of `IcebergAddFiles`, and route failed file paths to a structured JSON error sink for targeted retry.
- **Authentication Hygiene:** Always configure `rest.auth.type: "org.apache.iceberg.gcp.auth.GoogleAuthManager"` (never a static `Authorization: Bearer ...` token that expires after 1 hour), pass `header.x-goog-user-project: "${PROJECT_ID}"`, enable `header.X-Iceberg-Access-Delegation: "vended-credentials"`, and target the single-region endpoint `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`.

### 3.4 Dataflow `ICEBERG_CDC` & `DELTA_LAKE_CDC` (Beam `2.77.0+`) — Break-It `#13`

Full row-level `INSERT` / `UPDATE` / `DELETE` CDC migration via Dataflow Managed I/O requires **Apache Beam SDK `2.77.0+`** writing into Lakehouse with `mode: "merge-on-read"` and primary-key `equality_columns` (required when auto-creating a new target table):

- **`Managed.ICEBERG_CDC`:** Runs in either **batch mode** (bounded by `start_snapshot_id` and `end_snapshot_id`) or **streaming mode** (`streaming: true`, `poll_interval_seconds` default `60`, minimum `1`). Request `include_metadata_columns: ["CHANGE_TYPE", "COMMIT_SNAPSHOT_SEQUENCE_NUMBER"]` and map `change_type_column` on the `merge-on-read` Iceberg writer. *(Older Iceberg BigLake CDC examples prior to Beam `2.77.0` read append-only snapshots only and used 1-hour manual Bearer tokens; always standardize on Beam `2.77.0+` with `GoogleAuthManager`.)*
- **`Managed.DELTA_LAKE_CDC`:** Reads Delta Lake Change Data Feed files (`_change_data/` and `_delta_log/`), bounded by `start_version` / `end_version` (or `start_timestamp` / `end_timestamp`), with `include_metadata_columns: ["_commit_version", "_change_type"]`. On the `merge-on-read` Iceberg writer, set `sequence_number_column: "_commit_version"`, `equality_columns`, and (for Portable Runner) `change_type_map` mapping `insert -> INSERT`, `delete -> DELETE`, `update_preimage -> UPDATE_BEFORE`, and `update_postimage -> UPDATE_AFTER`.

Four hard limitations of `DELTA_LAKE_CDC` (the core of **Break-It `#13`**):
1. **Batch mode only:** Continuous streaming execution is unsupported; schedule incremental version-watermarked batch runs via Cloud Composer 3, Orchestration Pipelines, or Cloud Workflows.
2. **Cloud Storage (`gs://`) only — Amazon S3 is unsupported:** If your Delta table lives on `s3://` (or `abfss://`), you **must** first enable `delta.enableChangeDataFeed = true` on the source, stage both Parquet data files and `_delta_log/` + `_change_data/` to a `us-central1` GCS bucket via Storage Transfer Service (preserving `_delta_log/` ordering so data files arrive before commit JSONs!), and then point `DELTA_LAKE_CDC` at `gs://`.
3. **Unsupported Delta configurations:** Catalog-based Delta tables (such as direct Unity Catalog table names instead of GCS paths), Delta Lake protocol `<= 1.2.1`, and Automatic Change Data Feed are unsupported. Existing target tables on initial import must already match the source schema.
4. **No automatic schema evolution (both `ICEBERG_CDC` and `DELTA_LAKE_CDC`):** Neither connector automatically propagates upstream `ADD COLUMN`, type widening, or rename DDL. Pause the watermarked CDC job (or drain to the pre-DDL snapshot/version), apply the matching `ALTER TABLE` to the target Lakehouse Iceberg table, validate schema parity, and resume from the next snapshot/version.

---

## 4. Stage 3 — On-Premises Hadoop, Hive Catalog Endpoint, STS & BigQuery DTS (`08.3`)

### 4.1 Lakehouse Hive Catalog Endpoint as a Pragmatic Transition Bridge

Many legacy Hadoop, Cloudera, and Dataproc estates hold thousands of Apache Hive tables serialized in **Parquet, ORC, Avro, Delta Lake, CSV, or JSON** that cannot all convert to Apache Iceberg on Day 1. The **Lakehouse Hive catalog endpoint** (Preview) provides a serverless Hive-compatible metastore surface for Managed Service for Apache Spark while unifying discovery and Knowledge Catalog Insights ([About the Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore), [Use the Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore)):

- **Formats & Types:** Supports open analytical formats including Parquet, ORC, Avro, and Spark-managed Delta Lake (`_delta_log/`) alongside standard Hive primitive and complex types (`ARRAY`, `MAP`, `STRUCT`, `DECIMAL`), documented in [Supported formats and types](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types).
- **Key Limitations to Plan Around:** Documented in [Hive catalog endpoint limitations](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations):
  - **No credential vending** (credential vending is exclusive to the Apache Iceberg REST catalog endpoint)—Spark execution service accounts need direct least-privilege GCS/Managed Folder IAM.
  - **Delta Lake tables via Hive endpoint are read-only from BigQuery** and inherit external Delta table limits (no BigQuery CDC writes and no BigQuery Storage Read API acceleration).
  - Treat the Hive catalog endpoint as a **zero-rewrite landing bridge** to retire self-managed Hive Metastore databases immediately, then graduate strategic Silver/Gold tables to the Lakehouse Iceberg REST catalog (`P.C.N.T`) in Wave 2+.

### 4.2 Metastore Migrations (Dataproc Metastore & External HMS)

- **Dataproc Metastore (DPMS) -> Lakehouse:** Migrate existing DPMS metadata cleanly using `gcloud beta metastore services migrations start` specifying `--hive-catalog` and/or `--iceberg-catalog` and `--async` ([Migrate Dataproc Metastore](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)). Freeze or track DDL mutations during metadata cutover and verify table counts, partition locations, and `TBLPROPERTIES` post-migration.
- **External On-Premises / AWS Glue / Self-Managed HMS -> Lakehouse:** Follow the staged [External metastore migration](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration) pattern: export DDL/metadata inventory, rewrite `hdfs://` or `s3a://` locations to `gs://` `us-central1` paths, copy underlying files via Storage Transfer Service, register or convert tables into the Lakehouse Hive or Iceberg REST catalog, and attach Knowledge Catalog metadata exports/glossaries.

### 4.3 Storage Transfer Service (`tsop-agent` & Event-Driven Transfers) — Break-It `#14`

Storage Transfer Service delivers parallelized, **TLS 1.3-encrypted** bulk and incremental transfers with end-to-end checksum integrity validation ([Storage Transfer Service overview](https://docs.cloud.google.com/storage-transfer/docs/overview)):

- **Agentless Cloud-to-Cloud (AWS S3, Azure Blob / ADLS Gen2):** Zero agents to manage; supports Secret Manager credentials, federated identity, SAS tokens, multi-container Azure transfers, custom metadata preservation, and private routing over **Cross-Cloud Interconnect (CCI)**.
- **Agent-Based On-Premises (POSIX & HDFS):** Deploy containerized **`tsop-agent`** workers inside an **agent pool** on Linux hosts (or orchestrated on GKE) with uniform access to HDFS NameNode, DataNodes, KMS, and Kerberos KDC (supports Kerberos, simple auth, or no auth). Agents form a fault-tolerant collective—surviving single-host crashes and resuming automatically if all stop—scale dynamically mid-job (typically starting at `3` agents for POSIX or up to half the cluster node count for HDFS), and enforce **pool-level bandwidth caps (MB/s)** so migration traffic never starves production links.
- **Event-Driven Transfers (Near-Real-Time Sync):** Listen to **Amazon SQS** (for S3), **Azure Event Grid + Azure Storage Queues** (for Azure Blob/ADLS Gen2), or **Pub/Sub** (for GCS) to copy new and modified objects immediately without paying for full-bucket `LIST` sweeps after the initial seed.
- **Break-It `#14` — The Event-Driven Deletion Gap:** Event-driven Storage Transfer Service jobs propagate **creations and overwrites only—source object deletions are NOT propagated**. If a source Spark job runs `OVERWRITE` on a partition, executes GDPR `DELETE` + `VACUUM`, or cleans up temp files, deleted source files survive as **phantom objects** in GCS. For raw Parquet directories without a table transaction log, readers scan those deleted files and double-count revenue! Remediate by pairing event-driven sync with a **scheduled batch reconciliation sweep** (e.g., nightly or pre-cutover) using `delete_objects_unique_in_sink`, wrapped with a **blast-radius circuit breaker** (halt if candidate deletes exceed a configured percentage, such as `5%` of objects, to guard against accidental source bucket misconfiguration).

### 4.4 BigQuery Data Transfer Service (DTS) & Security Policy Translation

For structured legacy warehouses and SaaS pipelines, **BigQuery Data Transfer Service (DTS)** and **Cross-Cloud Transfer** schedule managed, serverless loads from Amazon Redshift, Teradata, Amazon S3, Azure Blob Storage, Snowflake, and Google/third-party sources—and also power Knowledge Catalog Managed Connectivity for Databricks Unity Catalog metadata (`dataSourceId: "databricks_unity"`).

Translate legacy Hadoop/warehouse access control systematically rather than granting coarse bucket `roles/storage.objectAdmin`:

| Legacy Control (Hadoop / Ranger / Hive / DW) | Google Cloud Lakehouse Target | Critical Migration Trap |
| :--- | :--- | :--- |
| HDFS directory POSIX ACLs | **GCS Managed Folders** (requires UBLA; works on flat & HNS) + IAM Conditions | Never grant direct bucket-wide `roles/storage.objectViewer` when Iceberg credential vending is enabled (Break-It `#3`) |
| Apache Ranger Hive DB / Table policies | Lakehouse Iceberg REST catalog/namespace/table ACLs (`roles/biglake.{admin,editor,viewer,metadataViewer}`) + BigQuery dataset/table IAM | Manage ACL JSON updates using optimistic `etag` locking to prevent concurrent overwrites |
| Ranger / Snowflake Row Filters | BigQuery **Row Access Policies** (`FILTER USING`, system-managed `roles/bigquery.filteredDataViewer`) | Never assign `filteredDataViewer` manually; keep RLS strictly single-org (use DP Clean Rooms cross-org) |
| Ranger / Unity Column Masking & Tags | **Policy Tags** + **`DataPolicy` v2** dynamic data masking + Data Governance Tags (`purpose=DATA_GOVERNANCE`) | Policy Tags are regional—replicate via `taxonomies:import` and separately sync IAM bindings (Break-It `#8`) |
| Kerberos service principals / IAM Users | Google Cloud Service Accounts, **Workload Identity Federation (WIF)**, **PAM JIT**, and **IAM Agent Identity** | Eliminate all static long-lived service account JSON keys |

---

## 5. Stage 4 — Platform Cutover Blueprints & Rollback Engineering (`08.4`)

### 5.1 Four-Phase Zero-Downtime Cutover Protocol

```mermaid
sequenceDiagram
    participant App as Upstream Producers
    participant Src as Legacy Platform
    participant Sync as STS / Dataflow CDC / DTS
    participant GCP as us-central1 Lakehouse
    participant Gate as Parity & SLA Gate
    participant BI as BI / ML / Agent Consumers

    Note over App,BI: Phase A — Bulk Seed + Continuous CDC
    App->>Src: Live production writes
    Src->>Sync: Initial backfill + ongoing deltas
    Sync->>GCP: Merge-on-Read / Managed load
    BI->>Src: Production reads (100%)

    Note over App,BI: Phase B — Shadow Reads & Parity Burn-In (7–14 days)
    App->>Src: Live production writes (or dual-write)
    Src->>Sync: Continuous deltas
    Sync->>GCP: Incremental commits
    BI->>Src: Primary production reads
    BI-->>GCP: Shadow read replay (latency + SQL parity)
    GCP->>Gate: Tier 1–4 checksums (COUNT + BIT_XOR + SUM)
    Gate-->>BI: Consecutive green windows verified

    Note over App,BI: Phase C — Atomic Consumer & Writer Cutover
    App->>Src: Brief write quiesce (or final watermark)
    Src->>Sync: Drain final CDC snapshot/version
    Sync->>GCP: Commit cutover snapshot & tag (cutover-v1)
    Gate->>GCP: Final zero-diff parity sign-off
    BI->>GCP: Flip stable view / semantic alias (100% reads)
    App->>GCP: Redirect production writers to GCP

    Note over App,BI: Phase D — Hypercare & Reverse-Sync Rollback Window
    GCP-->>Src: Optional bounded reverse-sync during hypercare
    Note over Src: Decommission ONLY after billing cycle + audit sign-off
```

### 5.2 Platform-Specific Cutover Summary (Including Legacy GCE Dataproc YARN)

| Source Platform | Recommended Seed & CDC Path | Key Platform-Specific Cutover Risk |
| :--- | :--- | :--- |
| **Databricks (GCP / AWS / Azure)** | On GCP: federate first via `GOOGLE_CLOUD_LAKEHOUSE` / UniForm v3. Cross-cloud: enable `delta.enableChangeDataFeed=true`, stage S3/ADLS -> GCS via STS (data before `_delta_log/`), run scheduled `DELTA_LAKE_CDC` (or `ICEBERG_CDC` if UniForm Iceberg REST), and translate notebooks to Managed Spark + Lightning Engine | `DELTA_LAKE_CDC` rejects `s3://` directly; Unity Catalog cluster-level `dbutils` & proprietary Photon UDFs need explicit mapping |
| **AWS (Glue / S3 / Redshift / EMR)** | Federate cold S3 via BigQuery Cross-Cloud Connections (GA); bulk move hot S3 via agentless STS (over CCI if high volume) + `IcebergAddFiles` (or `CopyFilesToGCS`); Redshift via Batch SQL Translator + BigQuery DTS; EMR Spark -> Managed Spark (`run-nqe-tool`) | S3 SQS event-driven STS skips deletes (Break-It `#14`); Redshift `DATEDIFF` argument order and `SUPER` JSON paths |
| **Snowflake** | Federate low-scan Horizon Iceberg tables first; migrate hot tables via Iceberg REST (`import-iceberg-tables` / `ICEBERG_CDC`) or Parquet unload -> STS -> BigQuery/Iceberg; Batch SQL Translator with metadata ZIP | `NUMBER(38, s)` -> `BIGNUMERIC` precision; Snowflake `VARIANT` null semantics; JavaScript/Snowpark procedures & Tasks -> Dataform / Composer 3 |
| **Microsoft Fabric / Azure (ADLS Gen2 / OneLake)** | Cross-cloud read for transitional tables; agentless multi-container STS from ADLS Gen2 (Event Grid + Storage Queue + nightly delete reconciliation); OneLake Delta tables staged to `gs://` -> `ReadFromDeltaLake` / scheduled `DELTA_LAKE_CDC` | Event Grid deletion gap (Break-It `#14`); T-SQL / Synapse procedural scripts; Entra ID -> Cloud Identity / WIF group mapping |
| **Legacy GCE Dataproc (YARN)** *(migration-source comparison)* | Lift Spark jobs directly to **Managed Service for Apache Spark** (serverless, optional Lightning Engine on C4A Axion) and migrate DPMS via `gcloud beta metastore services migrations start`; data already in GCS adopts Iceberg in-place via `register-table` or `IcebergAddFiles` | Init actions, custom YARN `hdfs://` scratch paths (replace with `gs://` or ephemeral shuffle), and Spark 2/3 -> 3.5/4.x API removals |

### 5.3 Objective Go / No-Go & Rollback Criteria

Never cut over on calendar optimism alone. Require **all six** quantitative gates before flipping consumers:
1. **Parity Gate:** Zero schema mismatches, `0` row-count drift, `0` `BIT_XOR` + `SUM` hash drift, and numeric variance `<= 0.00` (exact `NUMERIC`/`BIGNUMERIC`) across `N` consecutive cycles (typically `7` daily runs or `1` month-end close).
2. **Freshness / Lag Gate:** End-to-end CDC lag stays below target RPO (for example, `<= 15 min` for streaming/micro-batch, `<= 60 min` for scheduled `DELTA_LAKE_CDC`).
3. **Performance & Cost Gate:** Shadow-read `p95` latency meets consumer SLA and BigQuery slot/on-demand spend stays within `±15%` of modeled budget (accounting for the `10 MiB`/table floor).
4. **Security & Governance Gate:** IAM, Managed Folders, Credential Vending, RLS, Policy Tags/`DataPolicy` v2, CMEK, and VPC-SC rules pass positive **and** negative access tests (including Break-It `#3` bucket backdoor verification).
5. **Reconciliation Sweep Gate:** Final STS deletion reconciliation sweep completed cleanly with zero phantom objects remaining in GCS.
6. **Tested Rollback Gate:** An **Iceberg snapshot tag** (e.g., `pre-cutover-v1`) and BigQuery **table snapshot** exist, consumer endpoints sit behind an indirection layer (stable view / LookML connection / alias dataset), and a written reverse-cutover trigger defines the exact RTO (e.g., rollback immediately if `p99` exceeds `3x` SLA for `15 min` or any Tier 1 financial dashboard reports variance `> \$0.01`).

---

## 6. Key Takeaways & Further Reading

- Federate before you copy: let Formula `#4` (`cross_cloud_egress_breakeven`) drive which tables belong on Borderless Cross-Cloud Connections versus replicated `us-central1` Cloud Storage.
- Automate dialect conversion with Batch SQL Translator + metadata ZIPs, then prove equivalence with single-pass `(COUNT(*), BIT_XOR(h), SUM(CAST(h AS BIGNUMERIC)))` parity checks respecting BigQuery's `10 MiB`/table billing floor.
- Match the onboarding tool to storage reality: `register-table` for GCS Iceberg, Beam YAML `IcebergAddFiles` for zero-copy GCS Parquet, `CopyFilesToGCS` for S3/Azure Parquet, `ICEBERG_CDC` for Iceberg deltas, and STS-staged batch `DELTA_LAKE_CDC` (with manual pre-applied schema DDL) for Delta Lake CDF.
- Use the Lakehouse Hive catalog endpoint to retire on-premises/DPMS Hive metastores rapidly without rewriting ORC/Avro/Parquet, while pairing event-driven Storage Transfer Service with a circuit-broken periodic delete reconciliation sweep.

**Next:** Review the companion architectural decisions in [ADR 08 — Zero-Downtime CDC Migration & Cutover](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) and start [Lesson 08.1](../08_lakehouse_migration_and_zero_downtime_cutover/08.1_migration_assessment_sql_translator_and_parity_validation/README.md).

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
