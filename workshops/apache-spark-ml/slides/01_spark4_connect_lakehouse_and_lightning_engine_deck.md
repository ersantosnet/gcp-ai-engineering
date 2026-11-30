---
marp: true
theme: default
paginate: true
---

# Deck 01 — Apache Spark 4.x Connect, Open Lakehouse & Lightning Engine

**Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering (`Modules 00–03`)**

- **Target Runtimes:** Google Cloud Managed Service for Apache Spark (`2.3` Spark 3.5 LTS & `3.0` Spark 4.0)
- **Catalog Backbone:** Google Cloud BigLake Iceberg REST Catalog (`https://biglake.googleapis.com/iceberg/v1/restcatalog`)
- **Native Query Execution:** Lightning Engine (Apache Gluten + Meta Velox C++) & Google Axion `c4a-standard-*` ARM64
- **Companion References:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) • [Cheatsheet 01](../cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md) • [Cheatsheet 02](../cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md)

---

## Slide 2 — The 5-Runtime Execution Matrix (`Module 00`)

| Runtime Tier | Spark Session Mode | Primary Use Case |
| :--- | :--- | :--- |
| **Colab / Local IDE** | `ManagedSparkSession` Connect client (`SparkSession.builder.remote(...)`) | Zero-setup prototyping & educational discovery |
| **Colab Enterprise** | `ManagedSparkSession` (`SparkSession.builder.remote(...)`) | Vertex AI managed notebook with enterprise IAM |
| **Vertex AI Workbench** | `ManagedSparkSession` + `spark_ml_lab` helper CLI | Long-running engineering workstation & Terraform |
| **BigQuery Studio** | Native Managed Spark runtime (`2.3` / `3.0`) | Zero-copy SQL + PySpark inside BigQuery console |
| **Serverless Batch / GCE GPU** | `submit_serverless_batch` / `ensure_gce_gpu_cluster` | Distributed L4 GPU XGBoost, DDP, DeepSpeed & Ray |

- `spark_ml_lab.sessions.get_spark_session` (`ManagedSparkSession`) connects to remote Dataproc Serverless Spark Connect sessions (`3.0` or `2.3` Premium) with enforced session TTLs (`ttl="3600s"`).

---

## Slide 3 — Spark 4.x Connect Decoupled Client-Server Topology (`01.1`)

```mermaid
flowchart LR
    Client["Thin Python Client<br/>(Colab / Workbench / ADK)"]
    Server["Dataproc Serverless Driver<br/>(Spark Connect gRPC Server)"]
    Exec["Stateless Executors<br/>(Tungsten + Arrow Buffers)"]
    Client -->|"Unresolved Relation Proto"| Server
    Server -->|"Catalyst Physical Plan"| Exec
    Exec -->|"Zero-Copy Arrow RecordBatch"| Client
```

- **Zero Driver JVM on Client:** The notebook imports only `pyspark.sql.connect` + `grpcio` + `pyarrow`.
- **Server-Side Isolation:** User Python environments never collide with cluster JVM classpaths.
- **Deterministic Cleanup:** Exiting `with ManagedSparkSession(...) as spark:` tears down ephemeral sessions and updates `.spark_ml_lab_state.json`.

---

## Slide 4 — Catalyst 4-Phase Optimizer & Tungsten Binary Memory (`01.1`, `01.2`)

1. **Analysis:** Resolves `UnresolvedAttribute` / `UnresolvedRelation` against the BigLake Iceberg REST Catalog and `spark_catalog`.
2. **Logical Optimization:** Applies constant folding, predicate pushdown, projection pruning, and boolean simplification.
3. **Physical Planning & Cost Model:** Selects `BroadcastHashJoinExec` vs. `SortMergeJoinExec` and inserts `WholeStageCodegenExec` (`*` stages).
4. **Tungsten `UnsafeRow` Layout:**
   - 8-byte null bitset header + 8-byte fixed-width slots + variable-length tail buffer.
   - Eliminates Java object headers (`16B` per boxed primitive) and GC stop-the-world pauses.

---

## Slide 5 — Sparse vs. Dense `VectorUDT` Storage Physics (`01.2`)

$$12 \cdot \text{nnz} + 28 < 8d + 12 \iff \frac{\text{nnz}}{d} < \frac{2}{3} - \frac{4}{3d} \approx 0.667$$

```python
sparse_bytes, dense_bytes = 12 * nnz + 28, 8 * d + 12
use_sparse = sparse_bytes < dense_bytes  # Spark 4.2 Vector.compressed (~2/3 rule)
```

- Each stored non-zero costs `12` bytes (`int32` index + `float64` value) vs. `8` bytes per dense slot (`+28`B vs. `+12`B object headers in `Vector.compressed`).
- Use `vector_to_array` and `array_to_vector` (`pyspark.ml.functions`) to bridge `VectorUDT` columns and native Spark SQL arrays without Python UDF pickling.
- **Go deeper:** [Vectors, matrices & shapes (`00/01`)](../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) • [Hashing & similarity sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)

---

## Slide 6 — Distributed Hypothesis Testing & `Summarizer` (`01.3`)

- **Single-Pass Columnar Moments (`Summarizer`):**
  - Computes exact vector `mean`, `variance`, `count`, `numNonZeros`, `min`, and `max` in a single tree-aggregated stage.
- **Correlation Matrices (`Correlation.corr`):**
  - Supports `"pearson"` (linear dependence) and `"spearman"` (rank-transformed monotonic dependence) over `VectorUDT` columns.
- **Goodness-of-Fit & Independence (`ChiSquareTest`, `KolmogorovSmirnovTest`):**
  - Evaluates categorical feature independence ($\chi^2 = \sum \frac{(O - E)^2}{E}$) and empirical CDF divergence ($D_n = \sup_x |F_n(x) - F(x)|$) across distributed partitions.
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) • [Distributed aggregation & parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

---

## Slide 7 — Spark 4.x `@try_remote_fit` & `RemoteModelRef` Lifecycle (`01.4`)

```python
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import StandardScaler, VectorAssembler

pipeline = Pipeline(stages=[
    VectorAssembler(inputCols=["trip_distance", "fare_amount"], outputCol="raw_vec", handleInvalid="keep"),
    StandardScaler(inputCol="raw_vec", outputCol="features", withMean=True, withStd=True),
    LogisticRegression(featuresCol="features", labelCol="high_tip", maxIter=50),
])
# Triggers server-side @try_remote_fit RPC; returns lightweight RemoteModelRef proxy
pipeline_model = pipeline.fit(train_df)
```

- **Zero Data Leakage:** `StandardScaler` means $\mu_j$ and scales $\sigma_j$ are estimated exclusively on `train_df` (or inside each fold of `CrossValidator`).
- **Deterministic Reference Counting:** Deleting the client `PipelineModel` sends a `DeleteModel` RPC to release server memory.

---

## Slide 8 — Borderless Open Lakehouse: BigLake Iceberg v2/v3 & WAP (`02.1`)

- **BigLake Iceberg REST Catalog Endpoint:** `https://biglake.googleapis.com/iceberg/v1/restcatalog`
  - Mandatory headers: `header.x-goog-user-project=my-project-id` and `header.X-Iceberg-Access-Delegation=vended-credentials`.
- **Iceberg Format v3 Puffin Deletion Vectors:**
  - Row-level `DELETE` / `MERGE INTO` writes compact Puffin Roaring Bitmap deletion vectors (`write.delete.mode=merge-on-read`), avoiding whole-file Parquet rewrites.
- **Write-Audit-Publish (WAP) Pattern:**
  1. Create isolated branch `audit_feature_branch`.
  2. Write engineered features and run `Summarizer` null/schema quality gates.
  3. Fast-forward `main` only after all assertions pass.

---

## Slide 9 — Delta Lake 4.0 UniForm & Liquid Clustering (`02.2`)

| Table Capability | Delta Lake 4.0 Property / Command | Lakehouse Benefit |
| :--- | :--- | :--- |
| **Universal Format (`UniForm`)** | `delta.universalFormat.enabledFormats = 'iceberg'` | Automatically emits Iceberg metadata JSON alongside `_delta_log` commits |
| **Column Mapping** | `delta.columnMapping.mode = 'name'` | Required prerequisite for Delta UniForm Iceberg metadata translation |
| **Liquid Clustering** | `CLUSTER BY (pickup_location_id, pickup_date)` | Replaces rigid Hive directory partitions with Hilbert/Z-curve multi-column data skipping |
| **Incremental Re-Clustering** | `OPTIMIZE table_name` | Re-clusters only newly ingested files without rewriting already-clustered data files |

---

## Slide 10 — Lakehouse Feature Pipelines & LSH Similarity Joins (`02.3`, `02.4`)

- **High-Cardinality & Temporal Pipelines (`02.3`):**
  - `Imputer(strategy="median")` $\rightarrow$ `RFormula` / `OneHotEncoder` $\rightarrow$ `FeatureHasher(numFeatures=2**14)` $\rightarrow$ `Interaction` $\rightarrow$ `PCA`.
- **Sub-Quadratic Similarity Search (`02.4`):**
  - `BucketedRandomProjectionLSH` approximates Euclidean ($L_2$) distance:
    $$h_{\mathbf{a}, b}(\mathbf{x}) = \left\lfloor \frac{\mathbf{a} \cdot \mathbf{x} + b}{r} \right\rfloor$$
  - `MinHashLSH` approximates Jaccard distance over sparse binary token sets:
    $$P(h_{\min}(A) = h_{\min}(B)) = J(A, B) = \frac{|A \cap B|}{|A \cup B|}$$
  - **OR-Only Amplification (`numHashTables=L`):** Spark uses one hash per table (`p_cand = 1 - (1 - J) ** L`), then prunes false candidates using the exact distance threshold.
- **Go deeper:** [Hashing & similarity sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)

---

## Slide 11 — Lightning Engine: Apache Gluten + Meta Velox (`03.1`, `03.2`)

```mermaid
flowchart LR
    Cat["Spark Catalyst Physical Plan"] -->|"Substrait Protobuf"| Glu["Apache Gluten JNI Bridge"]
    Glu -->|"Off-Heap Arrow Buffers"| Vel["Meta Velox C++ SIMD Engine"]
    Vel -->|"SIMD Scans / Hash Joins / Aggs"| Out["Vectorized Feature Partitions"]
```

- **Activation (`2.3` Premium Tier):**
  - `spark.dataproc.lightningEngine.runtime=native`
  - `spark.dataproc.driver.compute.tier=premium` & `spark.dataproc.executor.compute.tier=premium`
- **Qualification (`run-nqe-tool`):** Analyzes Spark event logs (`gs://my-project-id-spark-staging/event-logs/`) to flag non-native `VeloxToRow` fallback blockers such as opaque Python `@udf` functions.

---

## Slide 12 — Adaptive Query Execution (AQE) & C4A Axion FinOps (`03.2`, `03.3`)

- **3 Runtime AQE Optimizations (`03.2`):**
  1. **Dynamic Partition Coalescing:** Merges small post-shuffle partitions toward `64 MB` (`advisoryPartitionSizeInBytes`) when `coalescePartitions.parallelismFirst=false` (default `true` favors cluster parallelism).
  2. **Dynamic Join Switching:** Converts `SortMergeJoin` to `BroadcastHashJoin` when runtime map statistics drop below `10 MB`.
  3. **Automated Skew Join Splitting:** Splits straggler partitions (`> 256 MB` and `> 5x` median) toward `max(advisoryPartitionSizeInBytes, mean(non_skewed))`.
- **Google Axion ARM64 (`c4a-standard-*` + `hyperdisk-balanced`, `03.3`):**
  - Delivers superior rows/sec per USD for CPU-bound Lakehouse ETL and feature engineering compared to baseline x86 instances.
- **Go deeper:** [Distributed aggregation & parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
