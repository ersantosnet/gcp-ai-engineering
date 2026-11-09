# Lesson 02.1 — Apache Iceberg Write-Audit-Publish (WAP), Point-in-Time Time Travel, Compaction & `pyiceberg`

> **Lesson Metadata:** **Module 02 (`02_open_lakehouse_feature_engineering`)** · **Estimated Time:** 55 minutes · **Level:** Advanced Cloud Data & AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Catalog & Dataset:** BigLake Iceberg REST Catalog (`project_lakehouse`) + BigQuery (`spark_ml_workshop`) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

When an upstream ETL job writes corrupted or null-heavy feature vectors directly into a production feature table consumed by online serving and offline model training, the blast radius is immediate: downstream training jobs ingest broken priors, and rolling back requires expensive manual table restores. At the same time, two structural hazards plague naive Lakehouse feature pipelines:
1. **Temporal Point-in-Time Feature Leakage:** Joining historical training labels against the *latest* state of a mutable customer feature table leaks future customer behavior (such as post-churn order cancellations) into historical training examples.
2. **Small-File Metadata & Planning Explosion:** Streaming or frequent micro-batch appends generate thousands of tiny Parquet files ($< 1\text{ MB}$ each), bloating Iceberg manifest lists, inflating driver query-planning latency, and degrading executor scan throughput.

**Apache Iceberg v2/v3** on **Google Cloud BigLake (`project_lakehouse`)** solves all three challenges natively:
- **Write-Audit-Publish (WAP):** Stage new feature commits onto an isolated Iceberg branch (`write.wap.enabled = 'true'`, `spark.wap.branch = 'audit_branch'`), run automated statistical quality assertions (`Summarizer` / null checks), and atomically promote the branch pointer to `main` via `CALL project_lakehouse.system.fast_forward(...)` in $O(1)$ metadata time.
- **Snapshot Time Travel (`TIMESTAMP AS OF` & `VERSION AS OF`):** Reconstruct exact historical feature states for reproducible ML training datasets.
- **Data File Compaction (`rewrite_data_files`) & `pyiceberg` Metadata Inspection:** Consolidate fragmented small files via `CALL project_lakehouse.system.rewrite_data_files(...)` and inspect table schemas and snapshot lineage from Python using `pyiceberg` and Iceberg metadata tables (`.snapshots`, `.history`, `.files`, `.manifests`).

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Configure an Apache Iceberg table in `project_lakehouse` (mirrored with `spark_ml_workshop`) for **Write-Audit-Publish (WAP)** using `'write.wap.enabled' = 'true'` and `spark.wap.branch`.
2. Execute automated data quality assertions on an isolated audit branch and atomically publish validated snapshots to `main` using `CALL project_lakehouse.system.fast_forward(...)`.
3. Prevent temporal feature leakage by querying historical table states with `TIMESTAMP AS OF` and `VERSION AS OF` across multi-snapshot tables (`project_lakehouse.silver.penguins_curated` and `project_lakehouse.gold.customer_order_features`).
4. Remediate small-file fragmentation using `CALL project_lakehouse.system.rewrite_data_files(...)` and quantify file-count reduction via the `.files` and `.snapshots` metadata tables.
5. Inspect Iceberg table schemas, partition specs, and snapshot lineage programmatically using `pyiceberg` (`import pyiceberg`, `pyiceberg.schema.Schema`, `pyiceberg.types`).
6. Diagnose and block a corrupted feature write + small-file explosion in **Stage 5 ("💥 Break-It at Scale")**.

## 🧮 Conceptual Foundation & Mathematical Formulation

### 1. Point-in-Time Snapshot Isolation (`TIMESTAMP AS OF`)

Let $\mathcal{S} = \lbrace s_1, s_2, \dots, s_M \rbrace$ be the sequence of immutable Iceberg snapshots committed to `project_lakehouse.gold.customer_order_features` at commit timestamps $t(s_1) < t(s_2) < \dots < t(s_M)$. For any training example $(u_i, y_i, t_{\text{label}, i})$, a leakage-free historical feature join resolves the snapshot $s^{\star}(t_{\text{label}, i})$ via:
$$s^{\star}(t_{\text{label}, i}) = \arg\max_{s \in \mathcal{S}} \lbrace t(s) : t(s) \le t_{\text{label}, i} \rbrace$$
In Spark SQL over BigLake Iceberg, querying a specific cutoff timestamp $T_{\text{cutoff}}$ executes:
```sql
SELECT * FROM project_lakehouse.silver.penguins_curated TIMESTAMP AS OF '2026-01-01 00:00:00'
```
Because Iceberg snapshots share unchanged Parquet data files across manifests (`Copy-on-Write` or `Merge-on-Read`), time-travel queries incur zero data duplication for unmodified partitions.

### 2. Small-File Planning Overhead & Compaction Gain (`rewrite_data_files`)

Suppose a streaming feature pipeline appends $K$ micro-batches into $P$ partitions, producing $F_{\text{before}} = K \cdot P$ small data files of average size $b_{\text{small}} \ll b_{\text{target}}$ (where the target Parquet split size is $b_{\text{target}} = 128\text{–}512\text{ MB}$). The scan planning and GCS object-open latency scales as:
$$T_{\text{scan}}(F, B_{\text{total}}) = F \cdot \tau_{\text{GCS-open}} + \frac{B_{\text{total}}}{B_{\text{throughput}}}$$
Running `CALL project_lakehouse.system.rewrite_data_files(table => 'project_lakehouse.silver.customer_features_wap')` bin-packs small files into target-sized files:
$$F_{\text{after}} = \left\lceil \frac{B_{\text{total}}}{b_{\text{target}}} \right\rceil \ll F_{\text{before}}, \qquad \Delta T_{\text{saved}} = (F_{\text{before}} - F_{\text{after}}) \cdot \tau_{\text{GCS-open}}$$

### 3. Apache Iceberg WAP, Time Travel & Maintenance Operations Matrix

| Iceberg Capability | Spark SQL / `pyiceberg` Syntax | Metadata / Storage Complexity | AI Engineering Guarantee |
| :--- | :--- | :--- | :--- |
| **Enable WAP** | `ALTER TABLE tbl SET TBLPROPERTIES ('write.wap.enabled'='true')` | $O(1)$ `metadata.json` property update | Allows staged writes isolated from `main` readers |
| **Stage on WAP Branch** | `SET spark.wap.branch = audit_branch` / `ALTER TABLE tbl CREATE OR REPLACE BRANCH audit_branch` | Writes new manifest & data files on branch ref | Downstream `main` queries and `spark_ml_workshop` consumers see zero unvalidated rows |
| **Atomic Fast-Forward** | `CALL project_lakehouse.system.fast_forward('tbl', 'main', 'audit_branch')` | $O(1)$ atomic pointer swap (`main` -> `audit_branch` snapshot) | Zero-copy promotion of audited features |
| **Time Travel** | `SELECT * FROM tbl TIMESTAMP AS OF ts` / `VERSION AS OF snap_id` | Reads historical `manifest-list` from snapshot ID | Eliminates temporal feature leakage & guarantees training reproducibility |
| **Compaction** | `CALL project_lakehouse.system.rewrite_data_files(table => 'tbl')` | Bin-packs small Parquet files into target file size | Restores vectorized Parquet scan speed |
| **`pyiceberg` SDK** | `import pyiceberg; from pyiceberg.schema import Schema` | Driver-side schema & REST catalog inspection | Zero-JVM metadata validation before launching Spark jobs |

### 4. Iceberg Metadata Inspection Tables (`.snapshots`, `.refs`, `.files`, `.manifests`)

| Metadata Table Suffix | Example Query on `project_lakehouse` | Primary Columns Inspected | Operational Use Case |
| :--- | :--- | :--- | :--- |
| **`.snapshots`** | `SELECT * FROM project_lakehouse.silver.customer_features_wap.snapshots` | `snapshot_id`, `parent_id`, `committed_at`, `operation`, `summary` | Resolve exact `VERSION AS OF` or `TIMESTAMP AS OF` training cutoffs |
| **`.refs`** | `SELECT * FROM project_lakehouse.silver.customer_features_wap.refs` | `name` (`main`, `audit_branch`), `type`, `snapshot_id` | Verify that `fast_forward` advanced `main` to the audited WAP branch |
| **`.files`** | `SELECT file_path, file_size_in_bytes, record_count FROM tbl.files` | `content`, `file_format`, `record_count`, `file_size_in_bytes` | Quantify small-file fragmentation before and after `rewrite_data_files` |
| **`.manifests`** | `SELECT path, added_data_files_count, partition_summaries FROM tbl.manifests` | `added_rows_count`, `existing_data_files_count`, `partition_summaries` | Audit partition pruning bounds and manifest list bloat |

### 5. `pyiceberg` Catalog & Schema Inspection Contract

Using `pyiceberg` (`pyiceberg.schema.Schema`, `pyiceberg.types.NestedField`, `pyiceberg.partitioning.PartitionSpec`), Python orchestration services can validate Iceberg field IDs, nullability contracts, and snapshot lineage directly from `metadata.json` before launching a Managed Spark Connect training job:
- Every column is tracked by an immutable integer `field_id` rather than column name, guaranteeing safe `ALTER TABLE ... RENAME COLUMN` evolution without breaking downstream `VectorAssembler` pipelines.
- Hidden partitioning (`days(event_ts)`) eliminates redundant date-string partition columns and prevents accidental full-table scans when querying timestamp ranges.
- Snapshot retention policies (`CALL project_lakehouse.system.expire_snapshots(...)`) can be coordinated with model registry lineage tags so active training `VERSION AS OF` snapshots are never prematurely garbage-collected.
- Manifest-level column bounds (`lower_bounds`, `upper_bounds`, `null_value_counts`) allow `pyiceberg` to pre-screen feature drift before scheduling distributed executors.

## 🏗️ Distributed Execution & Architecture

```mermaid
sequenceDiagram
    participant Py as "Python Client & pyiceberg<br/>(ManagedSparkSession)"
    participant Cat as "BigLake Iceberg REST Catalog<br/>(project_lakehouse)"
    participant Main as "Iceberg Table `main` Ref<br/>(Production ML Features)"
    participant Branch as "Isolated WAP `audit_branch`<br/>(spark.wap.branch)"
    participant BQ as "BigQuery Dataset<br/>(spark_ml_workshop)"

    Py->>Cat: "1. ALTER TABLE ... SET TBLPROPERTIES ('write.wap.enabled'='true')"
    Py->>Branch: "2. Stage new feature batch on `audit_branch`"
    Py->>Branch: "3. Audit null rates, row counts & schema via Spark + pyiceberg"
    alt "Audit PASSES (Zero Null Keys & Valid Distribution)"
        Py->>Cat: "4a. CALL project_lakehouse.system.fast_forward(table, 'main', 'audit_branch')"
        Cat->>Main: "5a. Atomic pointer advance (`main` -> audited snapshot)"
        Py->>Cat: "6a. CALL project_lakehouse.system.rewrite_data_files(table => ...)"
        Main-->>BQ: "7a. Synchronized Gold features available to spark_ml_workshop"
    else "Stage 5 Break-It: Audit FAILS (Corrupt Nulls Detected)"
        Py->>Cat: "4b. Reject fast_forward & drop/reset `audit_branch` (`main` untouched!)"
    end
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

```python
import pyiceberg
from pyiceberg.schema import Schema
from pyiceberg.types import DoubleType, LongType, NestedField, StringType

# 1. Inspect Iceberg schema contract with pyiceberg
feature_schema = Schema(
    NestedField(field_id=1, name="user_id", field_type=LongType(), required=True),
    NestedField(field_id=2, name="status", field_type=StringType(), required=True),
    NestedField(field_id=3, name="order_item_count", field_type=LongType(), required=True),
    NestedField(field_id=4, name="log_order_intensity", field_type=DoubleType(), required=False),
)
print(f"pyiceberg v{pyiceberg.__version__} schema fields: {len(feature_schema.fields)}")

# 2. Point-in-time Time Travel via TIMESTAMP AS OF on multi-snapshot Iceberg table
snaps_df = spark.read.format("iceberg").load("`project_lakehouse`.silver.penguins_curated.snapshots").orderBy("committed_at")
first_ts = str(snaps_df.collect()[0]["committed_at"])
historical_df = spark.sql(
    f"SELECT * FROM `project_lakehouse`.silver.penguins_curated TIMESTAMP AS OF '{first_ts}'"
)

# 3. Write-Audit-Publish (WAP) + fast_forward + rewrite_data_files compaction
wap_table = "`project_lakehouse`.silver.customer_features_wap"
spark.sql(f"ALTER TABLE {wap_table} SET TBLPROPERTIES ('write.wap.enabled'='true')")
spark.conf.set("spark.wap.branch", "audit_branch")
# After audit passes:
spark.sql(
    "CALL project_lakehouse.system.fast_forward("
    "'project_lakehouse.silver.customer_features_wap', 'main', 'audit_branch')"
)
spark.sql(
    "CALL project_lakehouse.system.rewrite_data_files("
    "table => 'project_lakehouse.silver.customer_features_wap')"
)
```

## 💥 Stage 5: Break-It at Scale — Corrupt Feature Batch & Small-File Fragmentation

### The Failure Mode
When a feature pipeline appends 20 micro-partitions directly to `main` without WAP isolation and one micro-batch contains corrupt negative order counts (`order_item_count < 0`) or null primary keys (`user_id IS NULL`):
1. Downstream ML training jobs reading `main` ingest the corrupted rows immediately.
2. The `.files` metadata table balloons with tiny fragmented Parquet files.

### Production Remediation
1. Stage the write on `spark.wap.branch = 'audit_branch'`.
2. Run a deterministic quality gate verifying `invalid_rows == 0`. When `invalid_rows > 0`, **abort `fast_forward`** so `main` remains 100% uncorrupted at its previous snapshot!
3. After promoting clean batches via `system.fast_forward`, invoke `CALL project_lakehouse.system.rewrite_data_files(...)` to compact small files.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of Iceberg WAP, `fast_forward`, `TIMESTAMP AS OF`, `rewrite_data_files`, and `pyiceberg` on `project_lakehouse` & `spark_ml_workshop` | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for WAP audit, `fast_forward`, `TIMESTAMP AS OF`, and `rewrite_data_files` SQL generation | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution executing WAP branch audit, `TIMESTAMP AS OF`, `rewrite_data_files`, and `pyiceberg` inspection | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/solution.py` |

## 📚 Official Apache Iceberg, PyIceberg & Google Cloud Documentation References

| Topic | Official Documentation URL | Primary Relevance |
| :--- | :--- | :--- |
| **Apache Iceberg Spark Queries (`TIMESTAMP AS OF`)** | `https://iceberg.apache.org/docs/latest/spark-queries/` | Time-travel queries (`TIMESTAMP AS OF`, `VERSION AS OF`) & `.snapshots` metadata tables |
| **Apache Iceberg Branching & WAP (`write.wap.enabled`)** | `https://iceberg.apache.org/docs/latest/branching/` | Write-Audit-Publish workflows & branch lifecycle management |
| **Apache Iceberg Spark Procedures (`fast_forward`, `rewrite_data_files`)** | `https://iceberg.apache.org/docs/latest/spark-procedures/` | `system.fast_forward`, `system.rewrite_data_files`, `system.expire_snapshots` |
| **PyIceberg Official Python SDK Documentation** | `https://py.iceberg.apache.org/` | Pythonic schema, catalog, and expression inspection (`pyiceberg`) |
| **Google Cloud BigLake Iceberg Tables on Managed Spark** | `https://docs.cloud.google.com/biglake/docs/iceberg-tables` | `project_lakehouse` REST catalog & BigQuery `spark_ml_workshop` federation |

---
**Navigation:** [⬅️ Back to Module 02 Overview](../README.md) · [Next: Lesson 02.2 — Delta Lake 4.x UniForm, Change Data Feed & Liquid Clustering ➡️](../02.2_delta_lake_uniform_cdf_and_liquid_clustering/README.md)
