# Module 02 — Open Lakehouse Medallion Feature Engineering (Apache Iceberg v2/v3, Delta Lake 4.x UniForm, BigQuery Storage API & LSH Entity Deduplication)

> **Module Scope:** **4 Cloud-Native Lessons (`02.1`–`02.4`)** · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Storage & Catalogs:** BigLake Iceberg REST Catalog (`project_lakehouse`, `public_lakehouse`) + Delta Lake `UniForm` on Cloud Storage + BigQuery Dataset (`spark_ml_workshop`) · **Zero Local JVM Fallback**

## 💡 Executive Overview

Enterprise machine learning systems fail in production far more frequently from **feature store corruption, temporal point-in-time leakage, small-file metadata explosion, and duplicate entity keys** than from suboptimal classifier architectures.

Module 02 bridges **Open Data Lakehouse table formats** (**Apache Iceberg v2/v3** and **Delta Lake 4.x**) with **high-dimensional `pyspark.ml.feature` engineering** on **Google Cloud Managed Service for Apache Spark**:
1. **Lesson `02.1` — Apache Iceberg Write-Audit-Publish (WAP), Point-in-Time Time Travel, Compaction & `pyiceberg`:** Enforces transactional feature quality gates via Iceberg branches (`write.wap.enabled`, `spark.wap.branch`, `system.fast_forward`), prevents temporal target leakage via `TIMESTAMP AS OF` snapshot queries, compacts fragmented data files via `system.rewrite_data_files`, and inspects manifest metadata via `pyiceberg`.
2. **Lesson `02.2` — Delta Lake 4.x `UniForm`, Change Data Feed (`readChangeFeed`), Liquid Clustering (`CLUSTER BY`) & `DeletionVectors` Guardrails:** Unifies Delta Lake writes with Iceberg/BigLake readers via `delta.universalFormat.enabledFormats = 'iceberg'`, incrementally refreshes modified customer feature vectors via `readChangeFeed`, replaces rigid Hive partitions with Hilbert-curve `CLUSTER BY`, and diagnoses the `DeletionVectors` vs. Iceberg v2 `UniForm` reader conflict.
3. **Lesson `02.3` (`02.3_bigquery_storage_api_and_spark_stored_procedures`):** Zero-copy Arrow reads from `spark_ml_workshop.customer_order_features` over the **BigQuery Storage Read API**, feature selection (`UnivariateFeatureSelector`, `ChiSqSelector`, `VarianceThresholdSelector`, `PCA`, `FeatureHasher`, `Interaction`, `QuantileDiscretizer`), and single-quote clean BigQuery Python Spark Stored Procedures (`OPTIONS(engine='SPARK')`).
4. **Lesson `02.4` (`02.4_locality_sensitive_hashing_and_entity_dedup`):** Sub-quadratic approximate similarity joins and entity deduplication over unstructured and high-dimensional feature vectors using `MinHashLSH`, `BucketedRandomProjectionLSH`, `Word2Vec`, `HashingTF`, `IDF`, `CountVectorizer`, and `DCT`.

## 🏗️ Medallion Feature Engineering Architecture (`project_lakehouse` & `spark_ml_workshop`)

```mermaid
flowchart TB
    subgraph BronzePlane["Bronze & Public Ingestion Plane"]
        Pub["Zero-Cost Public BigLake Iceberg<br/>(public_lakehouse & nyc_taxi_iceberg)"]
        Raw["project_lakehouse.silver.ecommerce_orders<br/>& project_lakehouse.silver.penguins_curated"]
    end

    subgraph SilverPlane["Silver Open Table Format & Quality Plane (Lessons 02.1 & 02.2)"]
        WAP["02.1 Apache Iceberg v2/v3 WAP & Time Travel<br/>(spark.wap.branch -> Audit -> system.fast_forward<br/>TIMESTAMP AS OF & system.rewrite_data_files + pyiceberg)"]
        Uni["02.2 Delta Lake 4.x UniForm, CDF & Liquid Clustering<br/>(CLUSTER BY + readChangeFeed + universalFormat='iceberg'<br/>delta.enableDeletionVectors='false' Guard)"]
    end

    subgraph GoldPlane["Gold Warehouse & Distributed Feature Selection Plane (Lessons 02.3 & 02.4)"]
        GoldIce["project_lakehouse.gold.customer_order_features<br/>(BigLake Iceberg Gold Feature Table)"]
        BQ["02.3 BigQuery Dataset: spark_ml_workshop<br/>(Storage Read/Write API + OPTIONS(engine='SPARK') Procedure<br/>UnivariateFeatureSelector / PCA / FeatureHasher)"]
        LSH["02.4 Locality-Sensitive Hashing & Text Feature Engine<br/>(MinHashLSH + BucketedRandomProjectionLSH<br/>approxSimilarityJoin & approxNearestNeighbors)"]
    end

    Pub --> WAP
    Raw --> WAP
    Raw --> Uni
    WAP --> GoldIce
    Uni --> GoldIce
    GoldIce <--> BQ
    GoldIce --> LSH
```

## 📚 Module 02 Lesson Map (`02.1` – `02.4`)

| Lesson | Title | Primary Lakehouse & Spark ML Capabilities | Cloud Run Mode |
| :--- | :--- | :--- | :--- |
| **[`02.1`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/README.md)** | **Apache Iceberg on BigLake: Write-Audit-Publish (WAP), Compaction & Time Travel** | Iceberg format v2 (`write.wap.enabled=true`), `spark.wap.branch` branch isolation, `CALL project_lakehouse.system.fast_forward(...)`, `TIMESTAMP AS OF` / `VERSION AS OF` point-in-time feature extraction, `CALL project_lakehouse.system.rewrite_data_files(...)`, and `pyiceberg` catalog inspection | Interactive Serverless Session (`runtime_version="3.0"`) |
| **[`02.2`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/README.md)** | **Delta Lake 4.x: UniForm Iceberg Compatibility, Change Data Feed (CDF) & Liquid Clustering** | Delta 4.x `CLUSTER BY (...)` Hilbert-curve Liquid Clustering, `delta.universalFormat.enabledFormats='iceberg'` (`UniForm`), `delta.enableChangeDataFeed=true` (`readChangeFeed=true`), and `DeletionVectors` (`delta.enableDeletionVectors`) vs Iceberg v2 reader compatibility | Interactive Serverless Session (`runtime_version="3.0"`) |
| **[`02.3`](./02.3_bigquery_storage_api_and_spark_stored_procedures/README.md)** | **BigQuery Storage Read/Write API, Spark Stored Procedures & Univariate Feature Selection** | `spark-bigquery-connector` (`viewsEnabled=true`, `Direct` / `Indirect` write methods), `CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS(engine='SPARK', runtime_version='2.2')`, and `UnivariateFeatureSelector` / `VarianceThresholdSelector` | BigQuery Spark Stored Procedure (`2.2`) + Serverless Session (`3.0`) |
| **[`02.4`](./02.4_locality_sensitive_hashing_and_entity_dedup/README.md)** | **Locality-Sensitive Hashing (`BucketedRandomProjectionLSH`, `MinHashLSH`) & Entity Deduplication** | Full text & vector pipeline (`Tokenizer`, `RegexTokenizer`, `StopWordsRemover`, `NGram`, `CountVectorizer`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`, `ElementwiseProduct`, `Normalizer`, `PolynomialExpansion`, `Interaction`, `VectorSizeHint`), `BucketedRandomProjectionLSH`, and `MinHashLSH` (`approxSimilarityJoin`, `approxNearestNeighbors`) | Interactive Serverless Session (`runtime_version="3.0"`) |

### Direct Artifact Index

| Lesson | Lesson Guide | Interactive Notebook | CLI Demo | Exercise Stub | Verified Solution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`02.1`** | [`README.md`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/README.md) | [`demo.ipynb`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/demo.ipynb) | [`demo.py`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/demo.py) | [`exercise.py`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/exercise.py) | [`solution.py`](./02.1_lakehouse_iceberg_wap_compaction_and_time_travel/solution.py) |
| **`02.2`** | [`README.md`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/README.md) | [`demo.ipynb`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/demo.ipynb) | [`demo.py`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/demo.py) | [`exercise.py`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/exercise.py) | [`solution.py`](./02.2_delta_lake_uniform_cdf_and_liquid_clustering/solution.py) |
| **`02.3`** | [`README.md`](./02.3_bigquery_storage_api_and_spark_stored_procedures/README.md) | [`02.3_bigquery_storage_api_and_spark_stored_procedures.ipynb`](./02.3_bigquery_storage_api_and_spark_stored_procedures/02.3_bigquery_storage_api_and_spark_stored_procedures.ipynb) | [`demo.py`](./02.3_bigquery_storage_api_and_spark_stored_procedures/demo.py) | [`exercise.py`](./02.3_bigquery_storage_api_and_spark_stored_procedures/exercise.py) | [`solution.py`](./02.3_bigquery_storage_api_and_spark_stored_procedures/solution.py) |
| **`02.4`** | [`README.md`](./02.4_locality_sensitive_hashing_and_entity_dedup/README.md) | [`02.4_locality_sensitive_hashing_and_entity_dedup.ipynb`](./02.4_locality_sensitive_hashing_and_entity_dedup/02.4_locality_sensitive_hashing_and_entity_dedup.ipynb) | [`demo.py`](./02.4_locality_sensitive_hashing_and_entity_dedup/demo.py) | [`exercise.py`](./02.4_locality_sensitive_hashing_and_entity_dedup/exercise.py) | [`solution.py`](./02.4_locality_sensitive_hashing_and_entity_dedup/solution.py) |

## 🧠 Key Intuitions & Systems Invariants

1. **Point-in-Time Snapshot Cutoffs & WAP Branch Isolation (`02.1`):**
   Query features from the latest committed Iceberg snapshot at or before each label's event timestamp (`SELECT ... TIMESTAMP AS OF cutoff_ts`) so future updates never leak into training. Isolate unvalidated writes on `spark.wap.branch = 'audit_branch'` and promote to `main` via `CALL project_lakehouse.system.fast_forward(...)` only after null-rate, cardinality, and distribution checks pass. Go deeper: [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).
2. **Incremental Change Data Feed & `UniForm` Reader Guardrails (`02.2`):**
   Reading `.option("readChangeFeed", "true").option("startingVersion", v0)` recomputes aggregates only for `user_id` keys touched between versions instead of re-scanning all $N$ rows, while `CLUSTER BY` maintains Hilbert-curve data skipping without Hive partition skew. When enabling `delta.universalFormat.enabledFormats = 'iceberg'` for Iceberg v2 readers, enforce `delta.enableDeletionVectors = 'false'`. Go deeper: [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).
3. **Hash Bucket Sizing & Multiple-Testing Control (`02.3`):**
   Size `FeatureHasher(numFeatures=...)` well above active vocabulary cardinality to bound unsigned `MurmurHash3` (`seed=42`) collisions, and screen wide BigQuery Storage API feature tables with `UnivariateFeatureSelector` (`selectionMode="fdr"` Benjamini–Hochberg or `"fwe"` Bonferroni) plus `PCA`. Go deeper: [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Hashing and similarity sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb).
4. **OR-Amplified Locality-Sensitive Hashing (`02.4`):**
   `MinHashLSH` (Jaccard overlap $J(A, B)$, requiring at least one non-zero entry per row) and `BucketedRandomProjectionLSH` (Euclidean bucket width `bucketLength = w`) use one hash per table and **OR-amplification only** across `numHashTables = L`: pairs collide in at least one table with probability $P_{\text{candidate}}(A, B) = 1 - (1 - J(A, B))^L$, and `approxSimilarityJoin`'s exact distance threshold prunes false candidates afterward. Go deeper: [Hashing and similarity sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [EDA for text and LLM datasets (`01/05`)](../../../learning/01-exploratory-data-analysis/05_eda_for_text_and_llm_datasets.ipynb) · [Dedup, decontamination, and splits (`19/04`)](../../../learning/19-dataset-engineering-and-synthetic-data/04_dedup_decontamination_and_splits.ipynb).

```python
p_candidate = 1.0 - (1.0 - jaccard_sim) ** num_hash_tables  # Spark OR-only LSH amplification
brp_bucket = int((unit_proj_a @ x + offset_b) // bucket_length)
```

## 🛡️ Module 02 Open Lakehouse Feature Governance & Quality Gates

| Governance Gate | Target Catalog / Dataset | Primary Mechanism | Production Failure Prevented |
| :--- | :--- | :--- | :--- |
| **`G-02.1a` WAP Branch Isolation** | `project_lakehouse` (Iceberg v2/v3) | `write.wap.enabled = 'true'`, `spark.wap.branch`, `system.fast_forward` | Corrupt or null-spiked feature micro-batches polluting `main` |
| **`G-02.1b` Point-in-Time Cutoff** | `project_lakehouse` & `spark_ml_workshop` | `SELECT ... TIMESTAMP AS OF` / `VERSION AS OF` + `pyiceberg` snapshot audit | Temporal label leakage from post-event feature mutations |
| **`G-02.1c` Bin-Pack Compaction** | `project_lakehouse` (`.files` metadata) | `CALL project_lakehouse.system.rewrite_data_files(...)` | Small-file metadata explosion and GCS open-stream latency |
| **`G-02.2a` Hilbert Liquid Clustering** | Delta Lake 4.x + `UniForm` (`project_lakehouse`) | `CLUSTER BY (user_id, status)` + `OPTIMIZE` | Hive partition skew and full-table rewrite on clustering key evolution |
| **`G-02.2b` Incremental CDF Refresh** | Delta Lake 4.x (`readChangeFeed`) | `.option("readChangeFeed", "true")` over `_change_type` | Full-table re-aggregation on small incremental order updates |
| **`G-02.2c` `DeletionVectors` Guard** | Delta `UniForm` -> BigLake / `spark_ml_workshop` | `delta.enableDeletionVectors = 'false'` when `universalFormat = 'iceberg'` | Silent reader incompatibility between Delta RoaringBitmap DVs and Iceberg v2 |
| **`G-02.3` BigQuery Storage & Spark Proc** | `spark_ml_workshop` | Arrow Storage Read API + `OPTIONS(engine='SPARK')` stored procedure | High-latency JDBC/CSV exports and unquoted procedure syntax errors |
| **`G-02.4` Sub-Quadratic LSH Dedup** | `project_lakehouse.gold` | `MinHashLSH` & `BucketedRandomProjectionLSH` `approxSimilarityJoin` | $O(N^2)$ Cartesian cross-join executor OOM during entity resolution |

## 🚀 Quickstart & Verification Commands

Ensure [`00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb) and `infra/bootstrap_lakehouse.py` (see [`infra/README.md`](../infra/README.md)) have seeded `project_lakehouse` and `spark_ml_workshop`:

```bash
# 1. Run Lesson 02.1 Iceberg WAP, time-travel, compaction & pyiceberg inspection
uv run --directory workshops/apache-spark-ml python \
  02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/demo.py

# 2. Run Lesson 02.2 Delta Lake UniForm, Liquid Clustering & Change Data Feed demo
uv run --directory workshops/apache-spark-ml python \
  02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/demo.py

# 3. Validate notebooks, Markdown, and links across Module 02
python3 tools/check_notebooks.py --require-executed \
  workshops/apache-spark-ml/02_open_lakehouse_feature_engineering
python3 tools/check_markdown.py workshops/apache-spark-ml/02_open_lakehouse_feature_engineering
python3 tools/check_links.py workshops/apache-spark-ml/02_open_lakehouse_feature_engineering
```

## 🏛️ Lakehouse Catalog & Dataset Topology (`project_lakehouse` & `spark_ml_workshop`)

| Catalog / Dataset Identifier | Storage Format & Protocol | Primary Tables Consumed / Produced in Module 02 |
| :--- | :--- | :--- |
| **`project_lakehouse`** | BigLake Iceberg REST Catalog (`gs://my-project-id-lakehouse/warehouse`) | `silver.penguins_curated`, `silver.customer_features_wap`, `gold.customer_order_features` |
| **`public_lakehouse`** | Public BigLake Iceberg Catalog (`gs://lakehouse-public-data`) | `ml_datasets.penguins`, `austin_bikeshare.bikeshare_trips` |
| **`spark_ml_workshop`** | BigQuery Native & Federated Dataset (`US` multi-region) | `customer_order_features`, `spark_feature_selection_proc` (`OPTIONS(engine='SPARK')`) |
| **Delta Lake `UniForm` Path** | Delta Lake 4.x + Iceberg Metadata (`gs://my-project-id-lakehouse/delta/`) | `customer_order_features_cdf` (`CLUSTER BY (user_id, status)`, `readChangeFeed=true`) |

### Companion Reference Hub Files

- **Textbook Chapter:** [`lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md`](../lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md)
- **Architecture Blueprint:** [`architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md`](../architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md)
- **Lakehouse & Feature Engineering Cheatsheet:** [`cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md`](../cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md)
