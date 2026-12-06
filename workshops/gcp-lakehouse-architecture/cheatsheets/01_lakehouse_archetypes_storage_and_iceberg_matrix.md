# Cheatsheet 01 — Lakehouse Archetypes, Storage Physics & Iceberg Matrix

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `01` (`01.1`–`01.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 01](../lectures/01_lakehouse_foundations_and_storage_physics.md) | [ADR 01](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Production selector for the five Google Cloud Lakehouse storage archetypes, Cloud Storage Hierarchical Namespace (`HNS`) physics, BigQuery Capacitor storage billing, regional Iceberg REST endpoints, Apache Iceberg v3 `.puffin` binary deletion vectors, `table-options`, `table-rules`, and zero-setup `US` public datasets.

## 1. Five Google Cloud Lakehouse Archetypes

Choose the storage archetype that matches your primary write engine, multi-engine openness, and ACID semantics.

| Archetype | Storage & Format | Primary Write Engine(s) | Multi-Engine Openness | Governance & Catalog | Best-Fit Workload |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. BigQuery Native** | Colossus / Capacitor (managed columnar) | BigQuery SQL, Storage Write API, Dataflow | Read via Storage Read API (Spark, BigFrames, DuckDB) | BigQuery IAM, RLS, CLS, Knowledge Catalog | Highest-throughput SQL analytics, BI Engine, `RANGE` SCD2, streaming micro-batch |
| **2. BigQuery Tables for Apache Iceberg (Managed)** | Customer GCS bucket / Parquet + Iceberg metadata | BigQuery SQL DML, Storage Write API, Pub/Sub, Dataflow | Open Parquet + Iceberg snapshots read by Spark, Trino, Flink, PyIceberg | BigQuery IAM + GCS bucket ownership + auto-compaction | Open customer-owned files on GCS with BigQuery-managed writes and automatic maintenance |
| **3. Lakehouse Iceberg REST Catalog (`P.C.N.T`)** | Customer GCS bucket / Iceberg v2 & v3 (`.puffin` DVs) | Managed Spark, Flink, Trino, PyIceberg, BigQuery DML (opt-in) | Full open multi-engine Iceberg REST (`v1/restcatalog`) | Lakehouse catalog/namespace/table ACLs + Credential Vending | Multi-engine open Lakehouse where Spark/Flink/BigQuery/Trino share one ACID catalog |
| **4. External Open Tables (Delta 4.0 UniForm / Parquet)** | Customer GCS bucket / Delta Lake log + UniForm Iceberg metadata | Spark, `deltalake` (`delta-rs`), Dataflow | Read via BigQuery, Spark, Trino, Iceberg readers (via UniForm) | BigQuery Cloud Resource Connection + Knowledge Catalog | Gradual Delta Lake onboarding and cross-engine interoperability without file rewrites |
| **5. Object Tables & Unstructured (`ObjectRef`)** | Customer GCS bucket / PDF, images, audio, video, binary | Application upload, STS, Cloud Run, Eventarc | Direct GCS URI + BigQuery `OBJ.*` metadata & multimodal SQL | Cloud Resource Connection + GCS Managed Folders IAM | Multimodal documents, media corpora, ML training inputs, AI enrichment pipelines |

### Adjacent Format & Platform Comparison Rows

Use these concise boundaries when scoping migrations or hybrid architectures:

| Technology | Role Relative to Google Cloud Lakehouse | Recommended Action |
| :--- | :--- | :--- |
| **Apache Hudi** | Open table format (`CoW` / `MoR`) common in legacy Hadoop and AWS EMR estates. | Read-only external migration source; convert or CDC-land into Iceberg v3 or BigQuery Native during modernization. |
| **Legacy GCE Dataproc (YARN)** | Self-managed Compute Engine Spark/Hadoop clusters for custom OS packages or stateful HDFS. | Prefer **Managed Service for Apache Spark** (serverless + Lightning Engine) for new Lakehouse workloads; retain GCE clusters only for specialized YARN/HDFS compatibility. |
| **OLTP Databases (AlloyDB, Cloud SQL, Spanner, Bigtable)** | Low-latency transactional state; DBA index and vacuum tuning stays in OLTP operations. | Connect to the Lakehouse via Datastream CDC, Change Streams, or federated `EXTERNAL_QUERY` (Module `05.3`) rather than running analytical scans on primary OLTP nodes. |
| **Apigee / Application Integration** | API gateway and enterprise SaaS event/workflow integration upstream of analytics. | Emit domain events to Pub/Sub or land API payloads into GCS Bronze; keep Lakehouse orchestration in Dataform, Composer 3, or Cloud Workflows. |
| **Data Agent Kit (DAK)** | Developer-side IDE/CLI skill and MCP pack for interactive data engineering. | Complements (does not replace) production Lakehouse agents built on ADK `2.15`, Hosted MCP servers, and Conversational Analytics API. |

## 2. Dual-Location Architecture & Regional Iceberg REST Endpoints

All writable workshop assets live in **`us-central1`**, while zero-setup public benchmarks stay read-only in **`US`**. Never join a `US` table directly against a `us-central1` table in the same SQL query (triggers Break-It `#1` cross-location error).

| Plane | Location | Endpoint / Warehouse URI | Required Headers |
| :--- | :---: | :--- | :--- |
| **Writable Regional Catalog** | `us-central1` | `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog` | `x-goog-user-project: <PROJECT_ID>`, optional `X-Iceberg-Access-Delegation: vended-credentials` |
| **Global Endpoint (Public `US` Reads)** | `US` | `https://biglake.googleapis.com/iceberg/v1/restcatalog` | `x-goog-user-project: <PROJECT_ID>` (caller pays) |
| **Public Warehouse 1** | `US` | `gs://lakehouse-public-data` (`22` namespaces incl. `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, `geo_us_boundaries`) | Read-only via global Iceberg REST endpoint |
| **Public Warehouse 2** | `US` | `gs://biglake-public-nyc-taxi-iceberg` (`public_data.nyc_taxicab`, `public_data.nyc_taxicab_2021`) | Read-only via global Iceberg REST endpoint |

### Single-Region Endpoint Template

Pattern: `https://biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog` (check [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) for newly added regions):

- **Americas:** `us-central1`, `us-east1`, `us-east4`, `us-east5`, `us-south1`, `us-west1`, `us-west2`, `us-west3`, `us-west4`, `northamerica-northeast1`, `northamerica-northeast2`
- **Europe:** `europe-west1`, `europe-west2`, `europe-west3`, `europe-west4`, `europe-west6`, `europe-west8`, `europe-west9`, `europe-west10`
- **Asia & Middle East:** `asia-south1`, `asia-south2`, `me-central2`

### Spark Iceberg REST `rest.auth.type` Client Split

| Client Execution Mode | `spark.sql.catalog.<cat>.rest.auth.type` | Notes |
| :--- | :--- | :--- |
| **Interactive `spark-sql` / CLI** | `google` | Built-in short alias supported by Iceberg `1.9` / `1.10` Google auth bundle. |
| **Managed Spark Session / Batch** | `org.apache.iceberg.gcp.auth.GoogleAuthManager` | Explicit FQCN set by `lakehouse_lab.catalog_ops.build_spark_iceberg_catalog_config(..., client_mode="dataproc_session")`. |

```bash
# Probe a regional or public Iceberg REST /v1/config endpoint (caller-billed)
curl -sS -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "x-goog-user-project: ${PROJECT_ID}" \
  -H "X-Iceberg-Access-Delegation: vended-credentials" \
  "https://biglake.googleapis.com/iceberg/v1/restcatalog/v1/config?warehouse=gs://lakehouse-public-data"
```

## 3. Cloud Storage Physics for Lakehouse Tiers

| Feature | Requirement / Constraint | Operational Benefit | Watchpoint |
| :--- | :--- | :--- | :--- |
| **Hierarchical Namespace (`HNS`)** | Set at bucket creation (`hierarchical_namespace { enabled = true }`); requires `UBLA = true`. | Atomic directory rename (`O(1)` metadata op) and up to `8x` higher initial read/write QPS for Spark, Iceberg, and GCS FUSE. | Cannot be toggled on an existing flat bucket; plan at Terraform Day 0. |
| **Managed Folders** | Requires `UBLA = true`; works on both flat and `HNS` buckets. | Folder-level IAM (`bronze/`, `silver/`, `gold/`) without creating dozens of buckets. | Additive IAM: bucket-level `roles/storage.objectViewer` still bypasses folder restrictions (Break-It `#3`). |
| **Rapid Cache** *(formerly Anywhere Cache)* | Zonal SSD read cache in same region as bucket (`USD 0.045/GiB-mo` + `USD 0.01/GiB` ingest, illustrative list snapshot). | Sub-millisecond repeat reads, cuts multi-region egress, boosts Spark/ML training I/O. | Size TTL to working-set reuse; cold single-pass scans add ingest cost without cache hits. |
| **Autoclass** | Bucket-level automated tiering (`Standard` -> `Nearline` -> `Coldline` -> `Archive`). | Zero retrieval fees and automatic cooling for historical Bronze/audit prefixes. | Not paired with manual lifecycle storage-class downgrade rules on the same bucket. |
| **Bucket Lock (WORM)** | Retention policy (`retention_period`); permanent once locked. | Regulatory immutable Bronze archive (SEC 17a-4, FINRA, HIPAA audit trail). | **Never lock** ephemeral dev/workshop buckets (`bucket_retention_period_seconds = 0` in `infra/variables.tf`). |
| **Dual-Region + Turbo Replication** | Two regions in same geography; RPO target `<= 15 min` for `100%` of newly written objects. | Fast cross-region object availability for Lakehouse Managed DR. | Pair with `conditionalFailoverReplicationTime` in Managed DR to prevent catalog-ahead-of-GCS skew. |
| **Soft Delete** | Default `7` days (`604800s`), range `0` or `7`–`90` days. | Protects against accidental Parquet/metadata object deletion. | High-churn uncompacted Iceberg staging accumulates soft-deleted storage cost unless tuned. |

## 4. BigQuery Capacitor Billing & Temporal `RANGE` SCD2

### Formula #1: `LOGICAL` vs. `PHYSICAL` Storage Billing Break-Even

Using illustrative `us-central1` list rates (`lakehouse_lab/pricing.json`, snapshot `2026-11-26`): logical active is `$0.02/GiB-mo` (`$0.01` long-term) and physical active is `$0.04/GiB-mo` (`$0.02` long-term).

```python
from lakehouse_lab.medallion_model import physical_vs_logical_breakeven

res = physical_vs_logical_breakeven(
    logical_tb=100.0,
    compression_ratio=4.0,
    time_travel_ratio=0.25,
    fail_safe_ratio=0.15,
)
# breakeven_compression_ratio = (0.04 / 0.02) * (1 + 0.25 + 0.15) = 2.8 -> recommends "PHYSICAL"
```

- **Rule of Thumb:** Switch a dataset to `PHYSICAL` only when `compression_ratio > 2 * (1 + time_travel_ratio + fail_safe_ratio)` measured from `INFORMATION_SCHEMA.TABLE_STORAGE`.
- **Break-It `#1` Trap:** High-churn staging tables (frequent `MERGE` / `TRUNCATE` + reload) inflate 7-day Time Travel + 7-day Fail-Safe physical bytes so `PHYSICAL` costs *more* than `LOGICAL`. Keep staging datasets `LOGICAL` (or shrink Time Travel window to `2` days when compliance permits).
- **Switching Caveat:** Changing a dataset's `storage_billing_model` takes `24` hours to apply and cannot be reverted for `14` days.

### Native `RANGE` Temporal SCD Type 2 Operators

| Function / Clause | Purpose |
| :--- | :--- |
| `RANGE<DATE>` / `RANGE<TIMESTAMP>` | Half-open `[start, end)` validity interval column (`NULL` end = currently active). |
| `RANGE_INTERSECT(r1, r2)` | Computes exact temporal overlap between two SCD2 dimension intervals. |
| `RANGE_SESSIONIZE(table, key, range)` | Coalesces adjacent or overlapping state intervals per business key. |
| `GAP_FILL(table, ts_col, bucket_width)` | Fills missing time-series buckets (`LOCF` or `LINEAR`) prior to joins or forecasting. |

## 5. Apache Iceberg v2 vs. v3, `table-options`, `table-rules` & Compaction

### Iceberg v3 `.puffin` Binary Deletion Vectors & Compaction (Formula #3)

| Write Mode | Delete Representation | Write Amplification | Read Merge Overhead | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Copy-on-Write (`cow`)** | None (rewrites entire touched Parquet file) | Highest on sparse random updates | `1.0x` (zero delete merge) | Read-heavy Gold marts with infrequent bulk rebuilds |
| **v2 Merge-on-Read (`mor`)** | Positional & equality delete Parquet files | Low write cost; delete files accumulate | Rises sharply as uncompacted deletes pile up | Moderate CDC updates when legacy v2 readers are required |
| **v3 Deletion Vectors (`v3_dv`)** | Roaring-bitmap binary deletion vectors in `.puffin` sidecars (one active DV per data file) | Minimal delete footprint (`~10x` smaller than v2 delete files in analytical model) | Low (`O(1)` bitmap lookup per row position) | High-frequency streaming CDC, GDPR deletes, and multi-engine DML |

Iceberg v3 also adds native **`VARIANT`** semi-structured columns, **geospatial** (`geometry`/`geography`) types, nanosecond timestamps, default column values, and row lineage.

### Key Lakehouse `table-options` & `table-rules`

| Property / Rule | Default / Accepted Values | Behavioral Contract |
| :--- | :--- | :--- |
| `gcp.biglake.table-management.enabled` | `'true'` / `'false'` | Enables automatic background compaction (`256 MB` target file coalesce) and snapshot/orphan GC (`5`-day default retention). **Requires** `gcp.biglake.bigquery-dml.enabled = 'true'`. |
| `gcp.biglake.bigquery-dml.enabled` | `'true'` / `'false'` | Permits BigQuery `INSERT`/`UPDATE`/`DELETE`/`MERGE` on Lakehouse Iceberg REST catalog tables. |
| `history.expire.max-snapshot-age-ms` | `432000000` (`5` days) | Snapshot age before auto-GC expires historical snapshots. |
| `history.expire.min-snapshots-to-keep` | `1` | Minimum retained snapshots per branch. |
| `write.parquet.compression-codec` | `'zstd'` or `'snappy'` | Preferred codecs (`zstd` for storage savings; `snappy` for CPU-bound streaming). |
| **WAP Tag/Branch Auto-GC Caveat** | Iceberg tags & branches | Auto-GC **skips** snapshots referenced by active tags or branches; expire stale Write-Audit-Publish branches on a schedule to avoid runaway GCS bills (Break-It `#2`). |
| **`table-rules` Nested Path Enforcement** | `gs://<bucket>/<namespace>/.../<table_random_suffix>` | Enforces nested table paths under namespace prefix with random suffixes for GCS shard distribution; rejects `..` and sibling-bucket escapes (`validate_table_rule_path`). Verify custom `write.data.path` behavior against current release notes in your target project before relying on it in production. |

### Small-File Planning Overhead (`small_file_planning_curve`)

Target **`128 MB`–`512 MB`** Parquet files (`256 MB` coalesce target). Writing `64`–`100` tiny files (live Break-It `#2`) shows measurable metadata overhead; scaling to `100,000` sub-`3 MB` files degrades query planning latency dramatically before reading a single column.

```sql
-- 4-part P.C.N.T Lakehouse Iceberg REST catalog table inspection & maintenance check
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.orders_v3` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  order_date DATE,
  amount_usd NUMERIC
)
PARTITION BY order_date
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG'
);
```

## Official Documentation

- [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs)
- [Lakehouse Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Borderless Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Iceberg v3 Binary Deletion Vectors](https://docs.cloud.google.com/lakehouse/docs/use-iceberg-v3-binary-deletion-vectors)
- [Lakehouse Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options) · [Lakehouse Table Rules](https://docs.cloud.google.com/lakehouse/docs/table-rules)
- [Apache Iceberg Puffin Specification](https://iceberg.apache.org/puffin-spec) · [Delta Lake UniForm](https://docs.delta.io/delta-uniform)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
