# Architecture Blueprint 01: Spark Connect ML (`@try_remote_fit`, `RemoteModelRef` & `AttributeRelation`) and Catalyst Execution Topology

> **Scope:** Module 01 (`` `01_spark_connect_and_pipelines` ``) — Decoupled Client-Server gRPC Protocol, Server-Side Model Handle Lifecycle, Catalyst/Tungsten Plan Translation, and Zero-Leakage Feature Pipelines
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md` `` | [Cheatsheet 03](../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)

## 1. Architectural Problem: Why Legacy Monolithic Py4J Drivers Fail at Enterprise Scale

In Apache Spark 2.x and 3.x, the Python `SparkSession` ran directly inside the Spark Driver node via an in-process Py4J socket bridge to the JVM `SparkContext`. While simple for batch jobs, monolithic Py4J drivers introduce four severe production failure modes for interactive ML engineering:
1. **Driver OOM & Multi-Tenant Instability:** A single user running `.toPandas()` or allocating a large NumPy matrix on the driver can exhaust driver RAM and crash the shared JVM `SparkContext` for all concurrent notebooks.
2. **Tightly Coupled Dependency Conflicts:** Upgrading Python packages (`scikit-learn`, `torch`, `pyarrow`, `pydantic`) on the client requires rebuilding the entire cluster image so driver and executor Python environments match byte-for-byte.
3. **Unresolved Logical Plans on the Client:** Every DataFrame transformation made synchronous round-trip Py4J reflection calls into the driver JVM just to validate column names.
4. **Heavy Model Serialization Over the Wire:** Fitting a multi-stage `Pipeline` with 50 trees or high-cardinality `TargetEncoder` lookup maps forced megabytes of model weights back to the client process after every `.fit()` stage.

Apache Spark 4.x (**Spark `4.1.2`** on Google Cloud Managed Spark runtime `3.0`) resolves these issues by decoupling the client and server via **Spark Connect over gRPC**, while unifying distributed ML under public `pyspark.ml.*` APIs.

## 2. Spark 4.x Spark Connect ML Internals (`try_remote_fit`, `RemoteModelRef` & `AttributeRelation`)

A critical architectural shift in Spark 4.x is the unification of the Spark Connect ML surface:
- In early Spark 3.5 previews, an experimental `pyspark.ml.connect` module offered a separate client-side subset of estimators. In Spark 4.x, `pyspark.ml.connect` is formally marked `@deprecated` (`Deprecated since version 4.0.0`).
- **Rule for Production Code:** Application code and workshop notebooks MUST import exclusively from public `pyspark.ml.*` (`from pyspark.ml import Pipeline`, `from pyspark.ml.feature import Imputer, StringIndexer, OneHotEncoder, TargetEncoder, VectorAssembler, StandardScaler`, `from pyspark.ml.functions import vector_to_array`).
- Under the hood, standard `pyspark.ml.*` classes detect an active Spark Connect session (`is_remote()`) and transparently delegate execution through three internal protocol primitives:
  1. **`try_remote_fit` (`@try_remote_fit` Decorator):** Wraps `Estimator._fit(dataset)` in `pyspark/ml/wrapper.py`. When connected to a Spark Connect server (`ManagedSparkSession`), `try_remote_fit` intercepts the local Py4J path, serializes the estimator's `Params` and input `DataFrame` logical plan into a protobuf `ml.MlCommand.Fit` message (`ExecutePlanRequest`), and dispatches training entirely to the remote Spark Connect server's `MLHandler`.
  2. **`RemoteModelRef` (Server-Side Model Handle & Garbage-Collected Cache):** Instead of downloading a multi-gigabyte fitted model over gRPC, the remote `MLHandler` registers the fitted JVM `Transformer` inside the server's session-scoped `MLCache` and returns a lightweight opaque reference ID wrapped in a client-side `RemoteModelRef`. When the client's Python `Model` object is garbage-collected (`__del__`), `RemoteModelRef` sends a `Delete` RPC so the server immediately frees JVM heap and off-heap memory.
  3. **`AttributeRelation` (Lazy Schema & Model Attribute Propagation):** When a client inspects model properties (such as `model.coefficients`, `model.intercept`, `model.summary.areaUnderROC`, or calls `model.transform(test_df)`), the client constructs a logical `AttributeRelation` protobuf node referencing the `RemoteModelRef` UUID and chains child attributes or transformation plans lazily without pulling intermediate datasets to the client.

```mermaid
sequenceDiagram
    autonumber
    participant Client as "Thin Python Client<br/>(Colab / Workbench / BigQuery Studio)"
    participant Decorator as "pyspark.ml.wrapper<br/>@try_remote_fit & RemoteModelRef"
    participant Server as "Managed Spark 3.0 Connect Server<br/>(MLHandler & MLCache)"
    participant Catalyst as "Catalyst Optimizer & Tungsten<br/>(WholeStageCodegen + Arrow)"
    participant Executors as "Serverless Spark Executors<br/>(Distributed Partitions)"

    Client->>Decorator: "pipeline_model = pipeline.fit(train_df)"
    Decorator->>Server: "gRPC ExecutePlanRequest(MlCommand.Fit, EstimatorProto, InputRelation)"
    Server->>Catalyst: "Analyze unresolved plan -> LogicalPlan -> PhysicalPlan"
    Catalyst->>Executors: "Execute distributed stage fits (Imputer, TargetEncoder, Estimator)"
    Executors-->>Server: "Aggregated sufficient statistics & fitted JVM PipelineModel"
    Server->>Server: "Store fitted PipelineModel in session MLCache[obj_id]"
    Server-->>Decorator: "ExecutePlanResponse(ObjRef=obj_id)"
    Decorator-->>Client: "Wrap obj_id in RemoteModelRef inside Python PipelineModel"
    Client->>Decorator: "preds_df = pipeline_model.transform(test_df)"
    Decorator->>Decorator: "Build lazy AttributeRelation(ref=RemoteModelRef, input=test_df)"
    Client->>Decorator: "preds_df.select(vector_to_array('probability')).limit(10).toPandas()"
    Decorator->>Server: "gRPC ExecutePlanRequest(AttributeRelation + Project[vector_to_array])"
    Server->>Catalyst: "Compile WholeStageCodegen + native vector_to_array projection"
    Catalyst->>Executors: "Score test partitions & stream top-10 rows as Arrow RecordBatch"
    Executors-->>Client: "Zero-copy Arrow IPC stream -> pandas.DataFrame"
```

## 3. Catalyst & Tungsten Physical Execution Topology for Feature Pipelines

When `pipeline_model.transform(test_df)` executes on the remote cluster, Spark translates the logical `AttributeRelation` DAG through **Catalyst** and **Project Tungsten**:

```mermaid
flowchart LR
    subgraph Logical["1. Spark Connect Logical Protobuf"]
        L1["Read Iceberg Scan<br/>(project_lakehouse.silver_trips)"]
        L2["AttributeRelation<br/>(RemoteModelRef: PipelineModel)"]
        L3["Project: vector_to_array('probability')"]
    end

    subgraph Optimized["2. Catalyst Optimized Plan"]
        O1["Column Pruning & Predicate Pushdown<br/>(Pushes filters into Iceberg Manifests)"]
        O2["Constant Folding & Null Propagation<br/>(Eliminates redundant casts)"]
        O3["Collapsed Transformer Projections<br/>(Fuses Imputer + Scaler math)"]
    end

    subgraph Physical["3. Tungsten Whole-Stage Codegen & Arrow"]
        P1["UnsafeRow Off-Heap Binary Memory<br/>(8-byte aligned fields + bitmask nulls)"]
        P2["WholeStageCodegen (Janino Java Bytecode)<br/>(Fuses virtual function calls into tight CPU loops)"]
        P3["Arrow RecordBatch IPC Serialization<br/>(vector_to_array -> double[] without Pickling)" ]
    end

    L1 --> L2 --> L3 --> O1 --> O2 --> O3 --> P1 --> P2 --> P3
```

### Critical Serialization Guardrail: `vector_to_array` vs. Python UDFs
- `pyspark.ml.linalg.VectorUDT` (`SparseVector` and `DenseVector`) is a custom Catalyst User-Defined Type backed by `UnsafeRow` structs `(type: Byte, size: Int, indices: Array[Int], values: Array[Double])`.
- Extracting probabilities via a Python `@udf( returnType=DoubleType() )` (`lambda v: float(v[1])`) forces Spark to deserialize every `UnsafeRow` on the JVM, pickle the `DenseVector` over a local socket to a Python worker process, index element `1`, and pickle the float back—degrading throughput by **15x–40x**.
- Using `from pyspark.ml.functions import vector_to_array` (`F.col("prob_arr")[1]`) executes **100% inside the JVM/Tungsten `WholeStageCodegen` loop**, converting `VectorUDT` directly into a native Catalyst `ArrayType(DoubleType())` with zero Python worker serialization.

## 4. Architectural Trade-Off & Decision Matrix

| Architectural Dimension | Legacy Py4J Driver (`Spark <= 3.4`) | Spark 4.x Connect (`@try_remote_fit` + `RemoteModelRef`) | Dataproc Serverless Batch (`spark_ml_lab.batches`) |
| :--- | :--- | :--- | :--- |
| **Client Memory Footprint** | High (`4–32 GB` JVM + Python driver heap) | Ultra-Low (`< 150 MB` thin gRPC Python client) | Zero persistent client (`fire-and-forget` REST API) |
| **Model Storage Location** | Pickled/Java-serialized into local driver JVM | Stored in remote server `MLCache` via `RemoteModelRef` | Persisted directly to `gs://my-project-id-lakehouse/models/` |
| **Plan Construction Latency** | Synchronous Py4J socket call per transformation | Zero-RPC lazy protobuf AST (`AttributeRelation`) on client | Compiled on remote batch driver at job startup |
| **Supported ML API Surface** | `pyspark.ml.*` + legacy `pyspark.mllib.*` RDDs | Public `pyspark.ml.*` (DataFrame pipelines, evaluators, tuning) | Full `pyspark.ml.*` + legacy RDD `pyspark.mllib.*` (`04.4`) |
| **Multi-Runtime Portability** | Locked to cluster's exact Python/JDK minor version | Portable across Local `uv`, Colab, Colab Enterprise, Workbench, BQ Studio | Packaged deterministically via `venv-pack` (`build_venv_archive.py`) |
| **Best Use Case** | Legacy on-prem YARN clusters | Interactive exploration, feature engineering, model prototyping | Scheduled KFP v2 retraining, multi-hour GPU training, RDD migration |

## 5. Sparse vs. Dense Vector Memory Threshold Formula

Inside `VectorAssembler`, Spark automatically selects between `DenseVector` and `SparseVector` representation per row to minimize `UnsafeRow` memory footprint and network shuffle bytes:
- A `DenseVector` of dimension $d$ consumes $8d$ bytes of payload (plus object header).
- A `SparseVector` with $k$ non-zero elements consumes $4k$ bytes for `indices` (`Int32`) plus $8k$ bytes for `values` (`Float64`) plus $4$ bytes for `size`, totaling $12k + 4$ bytes.
- Therefore, `SparseVector` uses strictly less memory whenever:

$$12k + 4 < 8d \implies \frac{k}{d} < \frac{2}{3} - \frac{1}{3d} \approx 0.667$$

When one-hot encoding high-cardinality categorical columns (e.g., `PULocationID` with $263$ NYC taxi zones), $k = 1 \ll 263$, so `OneHotEncoder` outputs a `SparseVector` that reduces memory consumption by **over 98%** compared to dense materialization.

## 6. Reference Code Blueprint & Module 01 Lesson Alignment

```python
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (
    Imputer,
    OneHotEncoder,
    StandardScaler,
    StringIndexer,
    TargetEncoder,
    VectorAssembler,
)
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

# 1. Temporal train/test split BEFORE any .fit() to prevent target/feature leakage
train_df = trips_df.filter(F.col("pickup_datetime") < F.lit("2025-02-01"))
test_df = trips_df.filter(F.col("pickup_datetime") >= F.lit("2025-02-01"))

# 2. Construct leakage-free pyspark.ml.Pipeline (dispatched remotely via @try_remote_fit)
pipeline = Pipeline(
    stages=[
        Imputer(inputCols=["trip_distance", "passenger_count"], outputCols=["dist_imp", "pass_imp"]),
        StringIndexer(inputCols=["payment_type", "PULocationID"], outputCols=["pay_idx", "pu_idx"], handleInvalid="keep"),
        OneHotEncoder(inputCols=["pay_idx"], outputCols=["pay_ohe"]),
        TargetEncoder(inputCols=["pu_idx"], outputCols=["pu_te"], labelCol="high_tip_label", smoothing=10.0),
        VectorAssembler(inputCols=["dist_imp", "pass_imp", "pay_ohe", "pu_te"], outputCol="raw_features"),
        StandardScaler(inputCol="raw_features", outputCol="features", withMean=False, withStd=True),
        LogisticRegression(featuresCol="features", labelCol="high_tip_label", maxIter=50, regParam=0.01),
    ]
)

# 3. Remote fit returns PipelineModel holding server-side RemoteModelRef handles
pipeline_model = pipeline.fit(train_df)

# 4. Lazy AttributeRelation transform + JVM-native vector_to_array projection
scored_df = pipeline_model.transform(test_df).withColumn(
    "positive_prob", vector_to_array(F.col("probability"))[1]
)
roc_auc = BinaryClassificationEvaluator(labelCol="high_tip_label", metricName="areaUnderROC").evaluate(scored_df)
```

| Lesson Directory | Architectural Focus | Key Spark 4.x / Connect Primitives Exercised |
| :--- | :--- | :--- |
| `` `01.1_spark_connect_grpc_and_catalyst_internals` `` | gRPC LogicalProto inspection, `@try_remote_fit`, `RemoteModelRef`, `AttributeRelation` | `df.explain(mode="formatted")`, zero-Py4J remote execution |
| `` `01.2_distributed_linear_algebra_and_sparse_matrices` `` | `DenseVector` vs. `SparseVector` memory layout, `vector_to_array`, `array_to_vector` | Native Catalyst array conversions without Python UDF pickling |
| `` `01.3_distributed_statistics_summarizer_and_hypothesis_testing` `` | Single-pass `Summarizer`, `Correlation.corr`, `ChiSquareTest`, `KolmogorovSmirnovTest` | Distributed moment aggregation before `.limit().toPandas()` |
| `` `01.4_leakage_free_pipelines_target_encoding_and_imputation` `` | Temporal split, `Pipeline`, `Imputer`, `TargetEncoder`, `OneHotEncoder`, `RFormula` | End-to-end zero-leakage feature engineering pipeline |

## 7. Anti-Patterns & Production Remediation

1. **Anti-Pattern — Importing `pyspark.ml.connect` Directly:**
   - *Symptom:* `FutureWarning: pyspark.ml.connect is deprecated since 4.0.0` or missing estimator classes (`GeneralizedLinearRegression`, `ALS`, `OneHotEncoder`).
   - *Remediation:* Import exclusively from `pyspark.ml`, `pyspark.ml.feature`, `pyspark.ml.classification`, `pyspark.ml.regression`, `pyspark.ml.evaluation`, and `pyspark.ml.tuning`. The `@try_remote_fit` dispatcher routes them over Spark Connect automatically.
2. **Anti-Pattern — Fitting Preprocessors Before `train_test_split` / Temporal Cutoff:**
   - *Symptom:* Inflated validation ROC-AUC that collapses in production because `Imputer`, `StandardScaler`, or `TargetEncoder` leaked future target statistics across the dataset.
   - *Remediation:* Partition the DataFrame first (`train_df = df.filter(F.col("pickup_ts") < cutoff_ts)`, `test_df = df.filter(F.col("pickup_ts") >= cutoff_ts)`), place all feature transformers inside a single `Pipeline(stages=[...])`, and call `pipeline.fit(train_df)` exclusively on `train_df`.
3. **Anti-Pattern — Calling `.toPandas()` on Unaggregated Lakehouse Tables:**
   - *Symptom:* gRPC stream exhaustion and client OOM on millions of rows.
   - *Remediation:* Push aggregations (`Summarizer.metrics("mean", "variance")`, `.groupBy().agg()`) down to Spark executors first, and only pull bounded summaries (`.limit(1000).toPandas()`) to the client for Matplotlib visualization.

## 8. Official Documentation References

- [Apache Spark 4.x Spark Connect Architectural Overview](https://spark.apache.org/docs/latest/spark-connect-overview.html)
- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Google Cloud Managed Service for Apache Spark Interactive Sessions (`ManagedSparkSession`)](https://docs.cloud.google.com/dataproc-serverless/docs/guides/interactive-sessions)
- [Google Cloud BigQuery Studio Apache Spark Integration](https://docs.cloud.google.com/bigquery/docs/use-spark)
