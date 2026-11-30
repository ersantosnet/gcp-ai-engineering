# Lesson 02.2 — Delta Lake 4.x Universal Format (`UniForm`), Change Data Feed (`readChangeFeed`), Liquid Clustering (`CLUSTER BY`) & `DeletionVectors` Guardrails

> **Lesson Metadata:** **Module 02 (`02_open_lakehouse_feature_engineering`)** · **Estimated Time:** 55 minutes · **Level:** Advanced Cloud Data & AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Storage & Catalogs:** Cloud Storage Delta Lake + BigLake Iceberg (`project_lakehouse`) + BigQuery (`spark_ml_workshop`) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

Modern AI engineering platforms frequently span multiple open table ecosystems: upstream transactional or streaming pipelines may write **Delta Lake** tables on Google Cloud Storage, while downstream **BigQuery (`spark_ml_workshop`)**, **BigLake (`project_lakehouse`)**, and **Vertex AI Feature Store** workflows expect **Apache Iceberg** metadata. Historically, bridging Delta Lake and Apache Iceberg required duplicating multi-terabyte Parquet datasets or running fragile batch conversion jobs.

At the same time, feature engineering pipelines over mutable Delta tables suffer from three operational bottlenecks:
1. **Full-Table Feature Re-Computation:** Re-computing customer aggregations across 100 million historical rows when only 0.2% of users placed a new order wastes >99% of cluster compute.
2. **Rigid Hive Partition Skew (`PARTITIONED BY`):** Partitioning by high-cardinality keys (`user_id`) explodes small files, whereas partitioning by coarse dates (`event_date`) fails to prune point lookups during feature joins.
3. **Delta `DeletionVectors` vs. Iceberg v2 `UniForm` Incompatibility:** Enabling Delta Lake **Deletion Vectors** (`delta.enableDeletionVectors = 'true'`) writes RoaringBitmap soft-delete sidecars that **Iceberg v2 `UniForm` readers cannot parse**, silently breaking cross-engine interoperability unless guarded!

In this lesson, you will implement **Delta Lake 4.x Universal Format (`UniForm` / `delta.universalFormat.enabledFormats = 'iceberg'`)**, **Change Data Feed (`readChangeFeed`)** incremental feature updates, **Liquid Clustering (`CLUSTER BY`)**, and deterministic **`DeletionVectors`** compatibility guardrails on **Google Cloud Managed Service for Apache Spark**.

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Configure **Delta Lake Universal Format (`UniForm`)** via `'delta.columnMapping.mode' = 'name'` and `'delta.universalFormat.enabledFormats' = 'iceberg'` so a single set of Parquet data files is simultaneously queryable by Delta Lake, Apache Iceberg (`project_lakehouse`), and BigQuery (`spark_ml_workshop`).
2. Replace static `PARTITIONED BY` clauses with Hilbert-curve **Liquid Clustering (`CLUSTER BY (user_id, status)`)** for multi-dimensional data skipping without small-file explosion.
3. Enable and consume **Change Data Feed (`delta.enableChangeDataFeed = 'true'`, `.option("readChangeFeed", "true")`)** to incrementally update `pyspark.ml` feature vectors for only affected `user_id` keys (`_change_type` in `insert`, `update_postimage`, `delete`).
4. Diagnose and prevent the **`DeletionVectors` (`delta.enableDeletionVectors = 'true'`) + `UniForm` (`delta.universalFormat.enabledFormats = 'iceberg'`)** protocol conflict in **Stage 5 ("💥 Break-It at Scale")**.

## 🧠 Intuition First

### Incremental Feature Rollups via Change Data Feed (`readChangeFeed`)

- **What it does:** Updates additive user features by scanning only rows modified between Delta commit versions instead of recomputing aggregations across the entire historical table.
- **Why you care:** When `0.5%` of customers place a new order (`alpha = 0.005`), full-table recomputation wastes `99.5%` of cluster scan and shuffle I/O (`200x` extra bytes).
- **Knob to turn:** Enable `'delta.enableChangeDataFeed' = 'true'` and read increments with `.option("readChangeFeed", "true").option("startingVersion", last_ver)`. Handle `_change_type` explicitly: filter to `('insert', 'update_postimage')` for latest-state lookups, or apply `+1` / `-1` signed weights across post-images and pre-images/deletes for exact additive rollups.
- **Formula:**
  $$F_{\text{new}}(u) = F_{\text{old}}(u) + \sum_{i \in \Delta D_u} w(\text{op}_i) \cdot x_i, \qquad w(\text{op}) \in \lbrace -1, +1 \rbrace$$
- **Python intuition:**
  ```python
  SIGN = {"insert": 1, "update_postimage": 1, "delete": -1, "update_preimage": -1}
  delta_items = sum(SIGN[r.change_type] * r.order_item_count for r in user_cdf_rows)
  updated_items = prior_items + delta_items
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Math Concept Index (`concept_index.md`)](../../../../learning/00-math-for-ai/concept_index.md)

### Space-Filling Liquid Clustering (`CLUSTER BY`) & `UniForm` v2 Guardrails

- **What it does:** Orders multi-column keys (`user_id`, `status`) along a 1-D Hilbert space-filling curve inside balanced `128–512 MB` Parquet files while generating Iceberg `UniForm` metadata over the same files.
- **Why you care:** Static Hive `PARTITIONED BY` across multiple columns multiplies directory counts (`C_1 * C_2`) into thousands of tiny `< 1 MB` files, and enabling Delta `DeletionVectors` writes RoaringBitmap sidecars that Iceberg v2 `UniForm` readers (`project_lakehouse`, `spark_ml_workshop`) cannot parse.
- **Knob to turn:** Use `CLUSTER BY (user_id, status)` with periodic `OPTIMIZE` to cluster newly appended files incrementally, set `'delta.columnMapping.mode' = 'name'` + `'delta.universalFormat.enabledFormats' = 'iceberg'`, and enforce `'delta.enableDeletionVectors' = 'false'` for Iceberg v2 interoperability.
- **Python intuition:**
  ```python
  # Tight Hilbert-clustered file [min, max] bounds prune irrelevant Parquet files on read:
  can_skip_file = (target_user < file_meta.min_user) or (target_user > file_meta.max_user)
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb)

### Delta Lake 4.x Capabilities & Open Lakehouse Interoperability Matrix

| Feature | DDL / Table Property / Read Option | Storage & Protocol Behavior | Interoperability Contract with `project_lakehouse` & `spark_ml_workshop` |
| :--- | :--- | :--- | :--- |
| **Universal Format (`UniForm`)** | `'delta.columnMapping.mode' = 'name'`, `'delta.universalFormat.enabledFormats' = 'iceberg'` | Writes `_delta_log/*.json` AND generates Iceberg `metadata/*.metadata.json` + Avro manifests over the **same Parquet files** | Zero-copy queries from BigLake Iceberg (`project_lakehouse`) and BigQuery (`spark_ml_workshop`) |
| **Liquid Clustering** | `CREATE TABLE ... USING DELTA CLUSTER BY (user_id, status)` | Hilbert-curve Z-clustering inside `_delta_log` staged data files without Hive directory explosion | Preserves Iceberg manifest min/max column statistics for predicate pushdown |
| **Change Data Feed (CDF)** | `'delta.enableChangeDataFeed' = 'true'` + `.option("readChangeFeed", "true").option("startingVersion", 0)` | Appends `_change_data/` CDC blocks or inline CDC projections (`_change_type`, `_commit_version`, `_commit_timestamp`) | Powers sub-second incremental `VectorAssembler` feature refreshes |
| **Deletion Vectors (`DeletionVectors`)** | `'delta.enableDeletionVectors' = 'false'` *(Required for Iceberg v2 `UniForm`!)* | When `'true'`, writes RoaringBitmap soft-delete `.bin` files instead of rewriting Parquet files on `DELETE`/`UPDATE` | **Must be `'false'`** when `UniForm` targets Iceberg v2 readers (Iceberg v2 lacks Delta deletion vector support; Puffin DVs require Iceberg v3) |

### Change Data Feed (`_change_type`) Metadata Schema & Deduplication Contract

When `.option("readChangeFeed", "true")` is enabled on a Delta Lake 4.x table, Spark appends three reserved CDC metadata columns to every emitted row:

| Reserved CDF Column | Spark SQL Type | Emitted Values | Incremental Feature Engineering Rule |
| :--- | :--- | :--- | :--- |
| **`_change_type`** | `STRING` | `'insert'`, `'update_preimage'`, `'update_postimage'`, `'delete'` | Filter to `_change_type IN ('insert', 'update_postimage')` for latest entity state, or apply signed weights $w(\text{op}) \in \lbrace -1, +1 \rbrace$ for additive rollups |
| **`_commit_version`** | `BIGINT` | Monotonically increasing Delta log version ($0, 1, 2, \dots$) | Window by `PARTITION BY user_id ORDER BY _commit_version DESC` to pick the latest post-image per entity |
| **`_commit_timestamp`** | `TIMESTAMP` | UTC transaction commit timestamp in `_delta_log` | Join against training label cutoffs to prevent temporal feature leakage |

### `DeletionVectors` (`deletion vector`) Compatibility Audit Runbook

Before registering a Delta `UniForm` table with `project_lakehouse` or querying it from `spark_ml_workshop`:
1. Inspect `SHOW TBLPROPERTIES` and verify `'delta.universalFormat.enabledFormats' = 'iceberg'` and `'delta.columnMapping.mode' = 'name'`.
2. Confirm `'delta.enableDeletionVectors' = 'false'` so zero RoaringBitmap deletion vector sidecars exist in `_delta_log`.
3. If an existing table had `DeletionVectors` enabled previously, disable the property (`ALTER TABLE ... SET TBLPROPERTIES ('delta.enableDeletionVectors' = 'false')`) and execute `REORG TABLE ... APPLY (PURGE)` to compact all soft-deleted rows into clean Parquet files before syncing `UniForm` metadata.
4. Execute `OPTIMIZE` after bulk `MERGE` or `INSERT` batches so Hilbert-curve Liquid Clustering (`CLUSTER BY`) packs new data files and refreshes `UniForm` Iceberg manifests in a single transaction.
5. Verify via `DESCRIBE EXTENDED` that the generated Iceberg `metadata.json` location matches the `project_lakehouse` external catalog registration.
6. Confirm that downstream `spark_ml_workshop` federated queries read the identical row count and feature checksums as native Delta Lake queries.

## 🏗️ Distributed Execution & Architecture

```mermaid
flowchart LR
    subgraph DeltaWrite["Delta Lake 4.x Feature Pipeline (Managed Spark 3.0)"]
        DDL["CREATE TABLE ... USING DELTA<br/>CLUSTER BY (user_id, status)<br/>delta.enableChangeDataFeed = 'true'<br/>delta.columnMapping.mode = 'name'<br/>delta.universalFormat.enabledFormats = 'iceberg'<br/>delta.enableDeletionVectors = 'false'"]
        CDF["Incremental CDF Stream<br/>.option('readChangeFeed', 'true')<br/>(_change_type: insert / update_postimage / delete)"]
    end

    subgraph SharedGCS["Single Copy of Cloud Storage Parquet Files"]
        Parq["gs://my-project-id-lakehouse/delta/customer_order_features_cdf<br/>(Shared Parquet Data Files + _delta_log + Iceberg Metadata)"]
    end

    subgraph Consumers["Multi-Engine Open Lakehouse Consumers"]
        SparkML["Spark Connect ML Pipeline<br/>(Incremental VectorAssembler Refresh)"]
        BigLake["BigLake Iceberg REST Catalog<br/>(project_lakehouse.gold.customer_order_features)"]
        BQ["BigQuery Storage Read API<br/>(spark_ml_workshop.customer_order_features)"]
    end

    DDL --> Parq
    Parq --> CDF --> SparkML
    Parq --> BigLake
    Parq --> BQ
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

```python
# 1. Compatibility Guardrail: Reject DeletionVectors + Iceberg v2 UniForm collision
def validate_delta_uniform_properties(props: dict[str, str]) -> None:
    dv_enabled = props.get("delta.enableDeletionVectors", "false").lower() == "true"
    uniform_iceberg = "iceberg" in props.get("delta.universalFormat.enabledFormats", "").lower()
    if dv_enabled and uniform_iceberg:
        raise ValueError(
            "Conflict detected: delta.enableDeletionVectors='true' (DeletionVectors / deletion vector) "
            "is incompatible with Iceberg v2 UniForm readers (delta.universalFormat.enabledFormats='iceberg'). "
            "Set delta.enableDeletionVectors='false'."
        )

# 2. Liquid Clustering + UniForm + Change Data Feed DDL
delta_ddl = """
CREATE TABLE IF NOT EXISTS customer_order_features_delta (
    user_id BIGINT,
    status STRING,
    order_item_count BIGINT
)
USING DELTA
CLUSTER BY (user_id, status)
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.universalFormat.enabledFormats' = 'iceberg',
    'delta.enableDeletionVectors' = 'false'
)
"""

# 3. Reading Change Data Feed (readChangeFeed) for Incremental Feature Refresh
cdf_changes_df = (
    spark.read.format("delta")
    .option("readChangeFeed", "true")
    .option("startingVersion", 0)
    .load(f"gs://{cfg.gcs_lakehouse_bucket}/delta/customer_order_features_cdf")
)
```

## 💥 Stage 5: Break-It at Scale — `DeletionVectors` vs. Iceberg v2 `UniForm` Reader Conflict

### The Failure Mode
An engineer enables `'delta.enableDeletionVectors' = 'true'` on a table configured with `'delta.universalFormat.enabledFormats' = 'iceberg'` (`UniForm`) to speed up `MERGE` and `DELETE` operations.
- When `DELETE` executes, Delta Lake writes a RoaringBitmap deletion vector sidecar file rather than rewriting the Parquet file.
- However, downstream **Iceberg v2** readers (`project_lakehouse` and `spark_ml_workshop`) do not understand Delta Lake deletion vector sidecars (native Puffin deletion vectors were introduced only in the Apache Iceberg v3 specification). Consequently, either the `UniForm` metadata conversion stalls/forces an expensive background `REORG TABLE ... APPLY (PURGE)`, or v2 readers read stale deleted rows!

### Production Remediation
Always enforce a pre-deployment table-property check (`validate_delta_uniform_properties`) that rejects simultaneous `delta.enableDeletionVectors = 'true'` and `delta.universalFormat.enabledFormats = 'iceberg'` when targeting Iceberg v2 consumers, explicitly setting `'delta.enableDeletionVectors' = 'false'`.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of Delta `UniForm`, `CLUSTER BY`, `readChangeFeed`, and `DeletionVectors` compatibility guard over `project_lakehouse` & `spark_ml_workshop` | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for `UniForm` + `CLUSTER BY` + `readChangeFeed` + `DeletionVectors` validator | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution verifying incremental CDF feature refresh, `CLUSTER BY`, `UniForm`, and `DeletionVectors` guard | `uv run --directory workshops/apache-spark-ml python 02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/solution.py` |

## 📚 Official Delta Lake, Apache Iceberg & Google Cloud Documentation References

| Topic | Official Documentation URL | Primary Relevance |
| :--- | :--- | :--- |
| **Delta Lake Universal Format (`UniForm`) with Iceberg** | `https://docs.delta.io/delta-uniform/` | `delta.universalFormat.enabledFormats = 'iceberg'` & `delta.columnMapping.mode = 'name'` |
| **Delta Lake Liquid Clustering (`CLUSTER BY`)** | `https://docs.delta.io/delta-clustering/` | Dynamic Hilbert-curve clustering replacing static `PARTITIONED BY` |
| **Delta Lake Change Data Feed (`readChangeFeed`)** | `https://docs.delta.io/delta-change-data-feed/` | `delta.enableChangeDataFeed = 'true'` & `_change_type` incremental CDC |
| **Delta Lake Deletion Vectors (`DeletionVectors`)** | `https://docs.delta.io/delta-deletion-vectors/` | `delta.enableDeletionVectors` soft-delete bitmaps & `UniForm` v2 caveats |
| **Google Cloud Lakehouse — Using Delta Lake Tables on Spark** | `https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables` | Running Delta Lake & Iceberg `UniForm` workloads on Managed Spark & BigLake |

---
**Navigation:** [⬅️ Previous: Lesson 02.1 — Apache Iceberg WAP, Compaction & Time Travel](../02.1_lakehouse_iceberg_wap_compaction_and_time_travel/README.md) · [Back to Module 02 Overview](../README.md)
