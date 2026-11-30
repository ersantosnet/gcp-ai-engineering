# Lesson 01.1 — Spark Connect gRPC Architecture & Google Cloud Managed Serverless Runtime

> **Lesson Metadata:** **Module 01 (`01_spark_connect_and_pipelines`)** · **Estimated Time:** 45 minutes · **Level:** Intermediate / Advanced Cloud AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

In legacy Apache Spark 2.x and 3.x architectures, running PySpark from a Jupyter notebook or microservice required hosting the **Spark Driver JVM** inside the client process via a local Py4J socket. That tight coupling introduced three severe production failure modes:
1. **Driver Memory Exhaustion (OOM):** Any large model state, broadcast table, or accidental `.toPandas()` materialization crashed the notebook kernel directly.
2. **Dependency & JVM Version Drift:** Every client container had to install matching OpenJDK, Hadoop, Iceberg, and BigQuery connector JARs alongside Python packages.
3. **Zero Process Isolation:** Multiple users or agent workflows sharing a gateway competed for the same driver heap and garbage-collection pauses.

**Apache Spark 4.x** resolves this via **Spark Connect**, a decoupled client-server architecture over **HTTP/2 gRPC**. On **Google Cloud Managed Service for Apache Spark** (Runtime `3.0` / Apache Spark `4.1.2`), your notebook or Python script runs a lightweight client (`ManagedSparkSession`) that compiles DataFrame transformations and `pyspark.ml.Pipeline` estimators into **unresolved logical plan protocol buffers**. The remote Dataproc Serverless driver validates, optimizes, and executes the plan across autoscaled cloud executors connected to **BigLake Iceberg REST Catalogs** (`CREDENTIAL_MODE_VENDED_CREDENTIALS`).

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Explain how **Spark Connect** serializes unresolved logical plans (`Relation`, `Expression`, `Command`) over HTTP/2 gRPC to a remote Managed Spark `3.0` cluster.
2. Understand how Spark 4.x implements distributed ML over Spark Connect on the server side (`ModelCache`, `RemoteModelRef`, `try_remote_fit`, and `AttributeRelation`) while keeping user code 100% compatible with standard public `pyspark.ml` APIs.
3. Provision and inspect a cloud-native `ManagedSparkSession` via `spark_ml_lab.get_spark_session` pre-wired with three BigLake Iceberg REST Catalogs (`public_lakehouse`, `nyc_taxi_iceberg`, and `project_lakehouse`).
4. Build and fit a multi-stage public `pyspark.ml.Pipeline` (`StringIndexer` -> `VectorAssembler` -> `StandardScaler` -> `LogisticRegression`) remotely on `` `project_lakehouse`.silver.penguins_curated `` and inspect its physical execution plan (`_explain_string()`).
5. Diagnose and recover from two classic Spark Connect anti-patterns in **Stage 5 ("💥 Break-It at Scale")**: accessing `spark.sparkContext` (`[JVM_ATTRIBUTE_NOT_SUPPORTED]`) and pulling unaggregated partitions over gRPC via raw `.toPandas()`.

## 🧠 Intuition First

### Logical Plan Pushdown vs. Client Pull Over Spark Connect

- **What it does:** Compiles DataFrame transformations and `pyspark.ml.Pipeline` stages into a compact protocol-buffer plan on the client, executes scans and aggregations across remote Serverless executors, and returns only small model handles or summary tables.
- **Why you care:** Calling `.toPandas()` or `.collect()` on unaggregated Lakehouse tables streams `N * d * 8` raw bytes into a single client container and crashes the notebook kernel with an out-of-memory error, whereas server-side pushdown keeps client memory bounded at $O(d)$.
- **Knob to turn:** Provision sessions with `ttl_seconds=3600` (`ttl="3600s"`), keep heavy filtering, feature assembly, and `groupBy().agg()` rollups on the remote cluster, and call `.toPandas()` only on bounded summary results (`<= 1,000` rows). Never access `spark.sparkContext` (`[JVM_ATTRIBUTE_NOT_SUPPORTED]`) or deprecated `pyspark.ml.connect`.
- **Python intuition:**
  ```python
  client_pull_bytes = n_rows * n_features * 8          # O(N * d) -> client kernel OOM
  pushdown_wire_bytes = plan_proto_bytes + (n_features + 1) * 8  # ~4 KB plan + O(d) weights
  ```
- **Worked example:** On a `50,000,000`-row table with `16` `float64` features, a raw `.toPandas()` pull streams `6.40 GB` into the client process, whereas `Pipeline.fit(train_df)` over Spark Connect sends a `~4 KB` `ExecutePlanRequest` and returns a `RemoteModelRef` handle plus `136 B` of `LogisticRegression` weights.
- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Latency anatomy and roofline (`17/01`)](../../../../learning/17-inference-optimization-and-serving/01_latency_anatomy_and_roofline.ipynb)

### Server-Side Spark Connect ML Internals vs. Public `pyspark.ml` API

In Spark 4.x, the standard public `pyspark.ml` namespace transparently supports Spark Connect sessions:

| Architectural Layer | Legacy Py4J Driver Mode (Spark 3.x) | Spark 4.x Spark Connect Mode (Managed Spark `3.0`) | User Code Contract in This Workshop |
| :--- | :--- | :--- | :--- |
| **Client Session Type** | `pyspark.sql.SparkSession` (hosts local JVM driver context) | `pyspark.sql.connect.session.SparkSession` (pure Python gRPC stub via `ManagedSparkSession`) | Provision via `get_spark_session(..., runtime_version="3.0", ttl_seconds=3600)` |
| **Query & Plan Transport** | Py4J local socket reflection calls into `org.apache.spark.sql.Dataset` | Protocol Buffer messages (`ExecutePlanRequest`, `AnalyzePlanRequest`) over HTTP/2 gRPC | Inspect remote physical plan with `df.explain(mode="formatted")` or `df._explain_string()` |
| **Estimator `.fit(df)` Dispatch** | Client Python wrapper invokes `_fit_java()` via Py4J gateway | Public `Estimator.fit(df)` delegates via internal `@try_remote_fit` decorator to remote `MlCommand.Fit` | Always import standard public `from pyspark.ml import Pipeline`, `from pyspark.ml.classification import ...` |
| **Fitted Model Weight Storage** | Java `Model` lives in local driver JVM heap (`_java_obj`) | Weights reside in remote driver `ModelCache` referenced by client `RemoteModelRef` handle | Never import internal/deprecated `pyspark.ml.connect`; use public `pyspark.ml` classes |
| **Summary & Attribute Access** | Direct Py4J method calls on `model.summary` | Materialized lazily via `AttributeRelation` logical plan nodes on the server | Access `lr_model.coefficients`, `lr_model.intercept`, and `MulticlassClassificationEvaluator` |
| **Direct `spark.sparkContext`** | Available (`sc.parallelize`, `sc.broadcast`) | **Blocked** (`PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED]`) | Use `spark.range()`, `spark.createDataFrame()`, `F.broadcast()`, or `submit_serverless_batch()` |

### Serverless for Apache Spark Runtime & Lightning Engine Matrix

| Runtime Property / Capability | Recommended Setting | Architectural Role |
| :--- | :--- | :--- |
| **`runtime_version`** | `"2.3"` (Spark `3.5` LTS) or `"3.0"` (Spark `4.1.2` + Connect v2) | Managed Serverless Spark container runtime with zero cluster warm-up overhead |
| **`spark.dataproc.engine`** | `"lightningEngine"` | Vectorized native execution engine accelerating Parquet/Iceberg scans, joins, and aggregations |
| **`ttl_seconds`** | `3600` (`ttl="3600s"`) | Bounded 1-hour interactive session auto-termination guardrail |
| **`spark.sql.catalog.project_lakehouse`** | `org.apache.iceberg.spark.SparkCatalog` (`rest`) | BigLake Iceberg REST catalog federation with vended credentials |
| **`spark.dataproc.driver.compute.tier`** | `"standard"` / `"premium"` | Configurable driver and executor memory/CPU tiering for distributed `Pipeline.fit` |

> [!IMPORTANT]
> While `lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md` and `architectures/01_spark_connect_ml_and_catalyst_execution_topology.md` examine internal Spark Connect implementation mechanisms (`try_remote_fit`, `RemoteModelRef`, `AttributeRelation`), all runnable Python code in `01.1` (`demo.py`, `exercise.py`, `solution.py`, and `demo.ipynb`) **must exclusively import public `pyspark.ml` classes**. The early prototype package `pyspark.ml.connect` is deprecated in Spark 4.x and must never be imported.

## 🏗️ Distributed Execution & Architecture

The sequence diagram below traces how a public `pyspark.ml.Pipeline.fit(train_df)` call executes across the thin Python client, the Managed Spark `3.0` gRPC server, the BigLake Iceberg REST catalog, and Serverless executors:

```mermaid
sequenceDiagram
    participant Client as "Python Notebook / CLI Client<br/>(ManagedSparkSession)"
    participant Server as "Managed Spark 3.0 Driver<br/>(Spark Connect gRPC Service + ModelCache)"
    participant Catalog as "BigLake Iceberg REST Catalog<br/>(biglake.googleapis.com)"
    participant Exec as "Serverless Spark Executors<br/>(Catalyst + Tungsten + L-BFGS)"

    Client->>Server: "1. AnalyzePlan / Read `project_lakehouse`.silver.penguins_curated"
    Server->>Catalog: "2. Load Table Metadata & Vended GCS Credentials"
    Catalog-->>Server: "3. Iceberg v2 Snapshot Manifests & Data File URIs"
    Client->>Server: "4. Pipeline.fit(df) -> MlCommand(Fit) over HTTP/2 gRPC"
    Server->>Exec: "5. Stage 1-3: StringIndexer + VectorAssembler + StandardScaler stats"
    Exec-->>Server: "6. Aggregated Feature Means, StdDevs & Label Vocabulary"
    Server->>Exec: "7. Stage 4: Distributed L-BFGS Gradient & Hessian Aggregation"
    Exec-->>Server: "8. Converged LogisticRegression Weights & Intercept"
    Server->>Server: "9. Register Fitted Models in Server-Side ModelCache"
    Server-->>Client: "10. Return Public PipelineModel Handle (O(d) metadata)"
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

In `workshops/apache-spark-ml/`, all session creation is centralized in `spark_ml_lab`:

1. **Step-0 Fail-Fast Cloud Preflight (`verify_gcp_preflight()`):**
   Validates that `GOOGLE_CLOUD_PROJECT` is configured (rejecting template placeholders like `my-project-id`), verifies Application Default Credentials (ADC), and confirms Private Google Access subnetwork configuration (`projects/my-project-id/regions/us-central1/subnetworks/spark-ml-pga-subnet`).
2. **Pre-Wired BigLake Iceberg REST Catalogs (`build_spark_properties()`):**
   Every session automatically configures three Iceberg REST catalogs pointing to `https://biglake.googleapis.com/iceberg/v1/restcatalog` with `header.X-Iceberg-Access-Delegation = vended-credentials`:
   - `public_lakehouse` (`gs://lakehouse-public-data`, zero-cost public tables including `ml_datasets.penguins` and `austin_bikeshare.bikeshare_trips`)
   - `nyc_taxi_iceberg` (`gs://biglake-public-nyc-taxi-iceberg`)
   - `project_lakehouse` (`gs://my-project-id-lakehouse/warehouse`, writable Medallion `silver` and `gold` tables seeded by `infra/bootstrap_lakehouse.py`)
3. **Public `pyspark.ml.Pipeline` Execution:**
   ```python
   from pyspark.ml import Pipeline
   from pyspark.ml.classification import LogisticRegression
   from pyspark.ml.evaluation import MulticlassClassificationEvaluator
   from pyspark.ml.feature import StandardScaler, StringIndexer, VectorAssembler

   indexer = StringIndexer(inputCol="species", outputCol="label", handleInvalid="skip")
   assembler = VectorAssembler(
       inputCols=["culmen_length_mm", "culmen_depth_mm", "flipper_length_mm", "body_mass_g"],
       outputCol="raw_features",
       handleInvalid="skip",
   )
   scaler = StandardScaler(
       inputCol="raw_features",
       outputCol="features",
       withMean=True,
       withStd=True,
   )
   classifier = LogisticRegression(
       featuresCol="features",
       labelCol="label",
       maxIter=30,
       regParam=0.01,
   )
   pipeline = Pipeline(stages=[indexer, assembler, scaler, classifier])
   ```

## 💥 Stage 5: Break-It at Scale — Failure Modes & Production Guardrails

### Failure Mode 1: Direct JVM Access (`spark.sparkContext`) Over Spark Connect
- **Symptom:** Legacy code calling `spark.sparkContext.parallelize(...)`, `spark.sparkContext.broadcast(...)`, or `spark._jvm` raises `PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED] Attribute 'sparkContext' is not supported in Spark Connect`.
- **Root Cause:** Spark Connect intentionally isolates the client process from the remote driver JVM so multi-tenant clients cannot mutate JVM state or bypass Catalyst security boundaries.
- **Production Remediation:**
  - Replace `spark.sparkContext.parallelize(...)` with `spark.createDataFrame(...)` or `spark.range(...)`.
  - Replace `spark.sparkContext.broadcast(df)` with `pyspark.sql.functions.broadcast(df)`.
  - For legacy low-level jobs that genuinely require a driver JVM context handle, submit an ephemeral Serverless Batch job via `spark_ml_lab.submit_serverless_batch(...)` (covered in Lesson `04.4`).

### Failure Mode 2: Unbounded Client Pull (`raw_df.toPandas()`) vs. Server-Side Pushdown
- **Symptom:** Calling `.toPandas()` or `.collect()` on a raw multi-million-row Lakehouse table saturates the gRPC Arrow stream, spikes driver memory, and crashes the notebook kernel.
- **Production Remediation:** Push filtering, feature assembly, model scoring, and `groupBy().agg()` confusion-matrix or quantile summaries down into the remote Managed Spark cluster, and call `.toPandas()` only on bounded summary DataFrames ($\le 1{,}000$ rows).

### Failure Mode 3: Unbounded Interactive Session Drift Without Deterministic `teardown_owner`
- **Symptom:** Creating ad-hoc interactive Serverless Spark Connect sessions without a hard `ttl_seconds` bound or `try / finally` teardown block leaves idle compute sessions running after a notebook or CLI script exits.
- **Production Remediation:** Always provision interactive sessions via `get_spark_session(..., ttl_seconds=3600, owner_tag=OWNER_TAG)` and invoke `teardown_owner(OWNER_TAG, config=cfg)` inside a `finally:` block so `.spark_ml_lab_state.json` records zero active orphan resources.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of remote Spark Connect session, physical plan inspection, and `Pipeline` training | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.1_spark_connect_and_serverless_architecture/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for building the remote `pyspark.ml.Pipeline` | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.1_spark_connect_and_serverless_architecture/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution verifying remote `PipelineModel` coefficients and accuracy | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.1_spark_connect_and_serverless_architecture/solution.py` |

## 📚 Official Apache Spark & Google Cloud Documentation References

| Topic | Official Documentation URL | Architectural Relevance |
| :--- | :--- | :--- |
| **Apache Spark 4.x Spark Connect Overview** | `https://spark.apache.org/docs/latest/spark-connect-overview.html` | Decoupled gRPC client-server protocol & logical plan protobufs |
| **Google Cloud Managed Service for Apache Spark** | `https://docs.cloud.google.com/dataproc-serverless/docs/overview` | Serverless Spark sessions (`ttl="3600s"`), batches, and autoscaling |
| **Interactive Spark Connect Sessions on Dataproc** | `https://docs.cloud.google.com/dataproc-serverless/docs/guides/interactive-sessions` | `ManagedSparkSession` configuration, runtime `3.0`, and PGA subnets |
| **BigLake Iceberg REST Catalog** | `https://docs.cloud.google.com/biglake/docs/about-blms` | `https://biglake.googleapis.com/iceberg/v1/restcatalog` & vended credentials |
| **BigLake Public Datasets (`lakehouse-public-data`)** | `https://docs.cloud.google.com/lakehouse/docs/public-datasets` | Zero-cost public Iceberg datasets (`ml_datasets.penguins`) |

---
**Navigation:** [⬅️ Back to Module 01 Overview](../README.md) · [Next: Lesson 01.2 — Catalyst, Tungsten & Distributed Linear Algebra ➡️](../01.2_catalyst_tungsten_and_distributed_linalg/README.md)
