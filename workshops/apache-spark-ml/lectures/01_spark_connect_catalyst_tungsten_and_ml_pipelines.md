# Lecture 01 — Spark Connect 4.x Architecture, Catalyst, Tungsten, and Leakage-Free Distributed ML Pipelines

**Module Alignment:** `01_spark_connect_and_pipelines` (Lessons `01.1` through `01.4`)  
**Runtime Contract:** Google Cloud Managed Service for Apache Spark Runtime `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect)  
**Companion Navigation:** [`../README.md`](../README.md) · [`../00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb)

## 1. The Engineering Problem (Why Single-Node & Naive Distributed Code Fail)

Production machine learning systems rarely fail because a gradient descent solver diverges in isolation. They fail at the boundary between feature extraction, distributed shuffle topology, and client-driver memory isolation. When an engineering team attempts to scale a prototype built in single-node Pandas and Scikit-Learn to hundreds of millions of rows on a cloud lakehouse, three structural failure modes emerge immediately:

1. **Monolithic Driver JVM Coupled to the Client Kernel:**
   In legacy Apache Spark 2.x and 3.x architectures, the Python `pyspark` driver executed inside the same network and memory boundary as the local Java Virtual Machine (JVM) via a Py4J socket bridge. Every notebook kernel carried a multi-gigabyte JVM process, classpath conflicts with cloud connector JARs (`spark-bigquery-with-dependencies`, `iceberg-spark-runtime`), and direct exposure to `spark.sparkContext`. A single unguarded `.toPandas()` or large broadcast variable inside a shared JupyterHub or Vertex AI Workbench instance crashed the driver JVM and terminated every active query in the session.
2. **Client-Side Array Round-Tripping and Py4J Serialization Bottlenecks:**
   When feature engineering pipelines converted tabular columns into dense or sparse feature vectors (`DenseVector`, `SparseVector`), naive PySpark code frequently registered Python User-Defined Functions (UDFs) to extract probability arrays or compute vector norms:

   ```python
   # ANTI-PATTERN: Row-by-row Python Pickling serialization bottleneck
   extract_prob_udf = F.udf(lambda v: float(v[1]), DoubleType())
   scored_df = predictions.withColumn("churn_prob", extract_prob_udf(F.col("probability")))
   ```

   Executing a row-by-row Python UDF forces the Spark executor JVM to deserialize Tungsten off-heap binary memory into Java objects, serialize those rows over a local socket via `pickle` to a spawned Python worker process, execute a Python lambda, and serialize the float back into the JVM. Across 100 million rows, this doubles wall-clock latency and saturates executor CPU cores with serialization overhead rather than linear algebra.
3. **Temporal and Cross-Fold Data Leakage in Distributed Feature Pipelines:**
   In distributed tabular pipelines, computing global imputation medians (`Imputer`), target-encoding posterior means (`TargetEncoder`), or feature standard deviations (`StandardScaler`) on the entire table *before* splitting into temporal training and validation windows leaks future target distributions and out-of-sample statistics into the training set. Even worse, calling `.fit()` on individual transformers sequentially outside a unified `pyspark.ml.Pipeline` breaks cross-validation isolation: when `CrossValidator` evaluates $K$ folds over a hyperparameter grid, any preprocessor fitted outside the `Pipeline` leaks validation-fold statistics into every fold's training split.

Apache Spark 4.x (`4.1.2` on Google Cloud Managed Service for Apache Spark Runtime `3.0`) resolves all three problems simultaneously through **Spark Connect (gRPC decoupled client-server architecture)**, **native server-side ML dispatch (`@try_remote_fit`, `RemoteModelRef`, `AttributeRelation`)**, **Tungsten off-heap whole-stage code generation**, and **Catalyst-native vector projections (`vector_to_array`, `array_to_vector`)**.

## 2. Core Mental Model & Visual Intuition

To build an accurate engineering intuition for Spark 4.x on Google Cloud, think of your Python notebook or microservice as a **stateless compiler front-end** (~1.5 MB `pyspark-client`), while the remote `ManagedSparkSession` cluster acts as a **stateful distributed database and linear algebra execution engine**.

When you write DataFrame transformations or construct a `pyspark.ml.Pipeline`, no data resides in your local Python process:
- Every DataFrame transformation appends an unresolved AST node to a **Protocol Buffer logical plan (`spark.connect.Plan`)**.
- When you call `pipeline.fit(train_df)` in Spark 4.x, the standard `pyspark.ml` estimator detects the active Spark Connect session via the internal `@try_remote_fit` decorator and transmits an `MlCommand` (`Fit`) over HTTP/2 gRPC to the remote Managed Spark driver.
- Note that the experimental Spark 3.5 preview namespace `pyspark.ml.connect` is explicitly marked `@deprecated` in Spark 4.x because standard `pyspark.ml.*` estimators (`LogisticRegression`, `RandomForestClassifier`, `TargetEncoder`, `Imputer`, `StandardScaler`, `PCA`, `Pipeline`, `CrossValidator`) now run natively over Spark Connect!
- The remote driver executes the iterative distributed optimization across executors, caches the fitted JVM model in the server-side `MLCache`, and returns a lightweight pointer token (`RemoteModelRef`) to the Python client.
- When you call `model.transform(test_df)`, the client does not upload model weights back over the network; it embeds the `RemoteModelRef` identifier inside an `AttributeRelation` logical plan node so the server resolves the cached model weights directly inside Catalyst.

```mermaid
flowchart LR
    subgraph Client["Thin Python Client (Notebook / Microservice ~1.5 MB)"]
        DF["DataFrame AST<br/>(Unresolved Logical Plan)"]
        Est["pyspark.ml.Pipeline<br/>(@try_remote_fit Decorator)"]
        Ref["Client Model Proxy<br/>(Holds RemoteModelRef ID)"]
    end

    subgraph gRPC["HTTP/2 gRPC Wire (Spark Connect Protocol)"]
        FitReq["ExecutePlanRequest<br/>(MlCommand.Fit Proto)"]
        AttrPlan["Relation Proto<br/>(AttributeRelation + RemoteModelRef)"]
        ArrowStream["Arrow IPC RecordBatch Stream<br/>(Aggregated Metrics / Top-K)"]
    end

    subgraph Server["Managed Spark 3.0 Driver & Executors (Apache Spark 4.1.2)"]
        Handler["SparkConnectMLHandler<br/>& Server MLCache"]
        Cat["Catalyst Optimizer<br/>& Whole-Stage CodeGen"]
        Tung["Tungsten Off-Heap Memory<br/>& BLAS/LAPACK Native Kernels"]
        Ice["BigLake Iceberg REST<br/>(vended-credentials)"]
    end

    DF --> Est
    Est -->|"1. Serialize Pipeline"| FitReq
    FitReq --> Handler
    Handler -->|"2. Distributed Fit"| Cat
    Cat <--> Tung
    Tung <--> Ice
    Handler -->|"3. Return Handle"| Ref
    Ref -->|"4. Lazy Transform"| AttrPlan
    AttrPlan --> Cat
    Cat -->|"5. Zero-Copy Collect"| ArrowStream
    ArrowStream --> Client
```

### Key Architectural Invariants of Spark Connect 4.x
- **Zero Local JVM Dependency:** `spark.sparkContext` and raw `rdd` operations raise `PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED]` by design. All distributed work flows through structured Catalyst plans or barrier/batch submission APIs.
- **Server-Side Model Lifetimes (`RemoteModelRef`):** Fitted model parameters live in the remote driver's `MLCache` and can be persisted directly to Google Cloud Storage (`gs://my-project-id-lakehouse/models/...`) via `model.write().overwrite().save(uri)` without ever passing through the client's network interface.
- **Metadata Propagation via `AttributeRelation`:** Spark ML transformers rely on DataFrame column metadata (`ml_attr`: nominal category dictionaries, vector dimension sizes, feature names) to validate downstream stages. Over Spark Connect, `AttributeRelation` binds the server-side `RemoteModelRef` transform output schema into the Catalyst logical plan so multi-stage `Pipeline` verification works lazily without forcing premature job execution.

## 3. Intuition & One Worked Example

Before fitting multi-stage `pyspark.ml` pipelines over millions of BigLake Iceberg rows in Lessons `01.1` through `01.4`, three quantitative intuitions govern memory safety, distributed summary aggregation, and leakage-free categorical encoding.

### 3.1 Distributed Mergeable Summaries (`Summarizer`, Gramian `treeAggregate`, `StandardScaler`)
- **What it does:** Summarizes each partition locally into `(count, mean, M2)` or a $d \times d$ outer-product Gramian matrix (`treeAggregate`) and merges those summaries across executors in one pass instead of shuffling raw feature rows.
- **Why you care:** Computing naive one-pass `float32` variance loses catastrophic precision at scale, and centering wide sparse vectors (`StandardScaler(withMean=True)`) turns every zero into a non-zero float and triggers executor `OutOfMemoryError`.
- **Knob to turn:** Keep `StandardScaler(withMean=False, withStd=True)` whenever `OneHotEncoder` or `HashingTF` feeds `VectorAssembler`, and compute multi-column moments in one scan with `pyspark.ml.stat.Summarizer`.
- **Python intuition:**
  ```python
  # Parallel Chan / Welford partition merge (exact across arbitrary partition splits)
  n_ab = n_a + n_b
  delta = mean_b - mean_a
  mean_ab = mean_a + delta * (n_b / n_ab)
  m2_ab = m2_a + m2_b + (delta ** 2) * (n_a * n_b / n_ab)
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Numerics and precision (`00/06`)](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Relationships, correlation, and leakage (`01/04`)](../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) · [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)

### 3.2 Empirical Bayes `TargetEncoder` Shrinkage & Misleading-Default Guardrail
- **What it does:** Replaces each high-cardinality category $c$ (such as `pickup_location_id` or `merchant_id`) with a weighted blend of its training-fold target rate $\bar{y}_c$ and the global training prior $\bar{y}$.
- **Why you care:** Raw category averages let singleton merchants with 1 fraud event memorize `1.0000` on the training set and collapse out-of-sample.
- **Knob to turn:** `TargetEncoder(smoothing=m, handleInvalid="keep")`. **Misleading-default trap:** PySpark defaults to **`smoothing=0.0`** (zero shrinkage!) and **does not cross-fit** training rows like scikit-learn's `TargetEncoder(cv=5)` — so always fit `TargetEncoder` strictly *inside* `Pipeline` *after* the temporal split and set `smoothing > 0` (e.g., `10.0`–`20.0`).
- **Formula:**
  $$\hat{e}_c = w_c \bar{y}_c + (1 - w_c)\bar{y}, \qquad w_c = \frac{n_c}{n_c + m}$$
- **Python intuition:**
  ```python
  w = n_cat / (n_cat + smoothing)
  encoded = w * cat_mean + (1.0 - w) * global_mean
  ```
- **Go deeper:** [Probability and information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [First look and EDA checklist (`01/01`)](../../../learning/01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb) · [Generalization, CV, and model selection (`02/05`)](../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb)

### 3.3 Worked Example: Smoothed `TargetEncoder` on a 3-Row Training Split ($m = 2.0$)
Consider 3 historical training trips ($n = 3$) with binary high-tip labels $y = [1, 1, 0]$ (global training prior $\bar{y} = \frac{2}{3} \approx 0.6667$) across pickup zones `"ZoneA"` ($n_{\text{ZoneA}} = 2$, $\bar{y}_{\text{ZoneA}} = 1.0$) and `"ZoneB"` ($n_{\text{ZoneB}} = 1$, $\bar{y}_{\text{ZoneB}} = 0.0$) at `smoothing = 2.0`:

| Row $i$ | Category $c_i$ & Label $y_i$ | Category Count $n_c$ & Raw Mean $\bar{y}_c$ | Shrinkage Weight $w_c = \frac{n_c}{n_c + 2}$ | Smoothed Encoding $x_{i3} = w_c \bar{y}_c + (1 - w_c)\bar{y}$ | Centered Deviation $x_{i3} - \bar{x}_3$ ($\bar{x}_3 = 0.7037$) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **Row 1** | `"ZoneA"`, $y_1 = 1$ | $n_c = 2, \thinspace \bar{y}_c = 1.0000$ | $2 / 4 = 0.5000$ | $0.5(1.0) + 0.5(2/3) = 5/6 \approx \mathbf{0.8333}$ | $+7/54 \approx \mathbf{+0.1296}$ |
| **Row 2** | `"ZoneA"`, $y_2 = 1$ | $n_c = 2, \thinspace \bar{y}_c = 1.0000$ | $2 / 4 = 0.5000$ | $0.5(1.0) + 0.5(2/3) = 5/6 \approx \mathbf{0.8333}$ | $+7/54 \approx \mathbf{+0.1296}$ |
| **Row 3** | `"ZoneB"`, $y_3 = 0$ | $n_c = 1, \thinspace \bar{y}_c = 0.0000$ | $1 / 3 \approx 0.3333$ | $\frac{1}{3}(0.0) + \frac{2}{3}(2/3) = 4/9 \approx \mathbf{0.4444}$ | $-14/54 \approx \mathbf{-0.2593}$ |

```python
import numpy as np

global_mean, m = 2.0 / 3.0, 2.0
x3 = np.array([(2 * 1.0 + m * global_mean) / (2 + m), (2 * 1.0 + m * global_mean) / (2 + m), (1 * 0.0 + m * global_mean) / (1 + m)])
centered_x3 = np.round(x3 - x3.mean(), 4)  # [+0.1296, +0.1296, -0.2593]; std(ddof=1) = 0.2245 -> z = [+0.5774, +0.5774, -1.1547]
```

Singleton `"ZoneB"` shrinks from raw `0.0000` toward the `0.6667` global prior (`0.4444`), and any unseen test-time zone (`"ZoneC"`, $n_c = 0$ under `handleInvalid="keep"`) receives $w_c = 0 \implies \hat{e}_{\text{ZoneC}} = 0.6667$ without crashing scoring.

## 4. Distributed Engine Internals

Understanding why a well-structured `pyspark.ml.Pipeline` runs 10x–40x faster than ad-hoc Python loops requires looking inside four layers of the Apache Spark 4.1.2 execution engine on Google Cloud Managed Spark Runtime `3.0`.

### 4.1 Spark Connect ML Dispatch (`@try_remote_fit`, `RemoteModelRef`, `AttributeRelation`)
In Spark 4.x, `pyspark.ml` unifies classic JVM execution and remote Spark Connect execution under a single API surface:
1. **`@try_remote_fit` Decorator (`pyspark/ml/base.py` & `pyspark/ml/connect/util.py`):**
   Every built-in `Estimator._fit(dataset)` method is wrapped by `@try_remote_fit`. At call time, `@try_remote_fit` checks `is_remote()`. When the active `SparkSession` is a remote Spark Connect session (such as `ManagedSparkSession`), `@try_remote_fit` intercepts the call before any local Py4J lookup occurs, serializes the estimator's `ParamMap` and input DataFrame `Plan` into a `pb2.MlCommand(fit=...)` message, and dispatches it via gRPC to the server's `SparkConnectMLHandler`.
2. **`RemoteModelRef` Server-Side Pointer & Lifecycle:**
   Once the remote driver completes the distributed training job (for example, L-BFGS iterations for `LogisticRegression` or tree-aggregated histograms for `RandomForestClassifier`), the fitted Scala `Model[_]` instance is registered in the session-scoped `MLCache` on the server under a UUID token. The server returns that UUID to the Python client wrapped in a `RemoteModelRef` object. When the Python client inspects summary attributes (`model.coefficients`, `model.summary.areaUnderROC`) or invokes `model.transform(df)`, the client sends an `MlCommand(fetch=...)` or `AttributeRelation` referencing the `RemoteModelRef` UUID.
3. **`AttributeRelation` Schema and `ml_attr` Propagation:**
   In multi-stage pipelines (`StringIndexer` -> `OneHotEncoder` -> `VectorAssembler` -> `LogisticRegression`), downstream stages inspect column metadata (such as the number of indexed categories) during schema analysis *before* data rows are materialized. Over Spark Connect, `Model.transform(dataset)` constructs an `AttributeRelation` protobuf node that pairs the child `Relation` with the `RemoteModelRef`. When Catalyst analyzes the plan on the server, it resolves `AttributeRelation` by invoking the cached JVM model's `transformSchema` and `transform` methods directly in the JVM.
4. **Why `pyspark.ml.connect` Is Deprecated in Spark 4.x:**
   Spark 3.5 introduced an experimental `pyspark.ml.connect` module that required separate imports and ran models via Python worker processes. In Spark 4.0 and 4.1.2, native Spark Connect support was merged directly into the core `pyspark.ml.*` classes via `@try_remote_fit`, `RemoteModelRef`, and `AttributeRelation`. Consequently, importing from `pyspark.ml.connect` emits a `DeprecationWarning`; production Spark 4.x code always imports directly from `pyspark.ml`, `pyspark.ml.feature`, `pyspark.ml.classification`, `pyspark.ml.regression`, `pyspark.ml.evaluation`, and `pyspark.ml.tuning`.

```mermaid
sequenceDiagram
    participant Py as "Python Client<br/>(pyspark.ml.Pipeline)"
    participant Dec as "@try_remote_fit<br/>(Client Interceptor)"
    participant Grpc as "SparkConnectMLHandler<br/>(Remote Driver JVM)"
    participant Cache as "Server MLCache<br/>(UUID -> Transformer)"
    participant Cat as "Catalyst & Tungsten<br/>(Executors)"

    Py->>Dec: "pipeline.fit(train_df)"
    Dec->>Grpc: "ExecutePlan(MlCommand.Fit, LogicalPlan)"
    Grpc->>Cat: "Stage 1..N Distributed Aggregation & L-BFGS"
    Cat-->>Grpc: "Fitted PipelineModel (JVM)"
    Grpc->>Cache: "Register UUID -> PipelineModel"
    Grpc-->>Py: "Return RemoteModelRef(uuid='m-8f3a...')"
    Py->>Grpc: "model.transform(test_df) -> AttributeRelation(uuid, test_plan)"
    Grpc->>Cache: "Lookup PipelineModel(uuid='m-8f3a...')"
    Grpc->>Cat: "Compile Whole-Stage CodeGen + vector_to_array"
    Cat-->>Py: "Arrow IPC Stream (Scored Predictions)"
```

### 4.2 Catalyst Logical-to-Physical Plan Compilation & Whole-Stage CodeGen
When a `PipelineModel.transform(df)` query executes alongside SQL feature expressions:
1. **Unresolved Logical Plan -> Analyzed Logical Plan:** Catalyst resolves table identifiers against the BigLake Iceberg REST Catalog (`public_lakehouse`, `nyc_taxi_iceberg`, `project_lakehouse`) and verifies `ml_attr` vector dimensions through `AttributeRelation`.
2. **Optimized Logical Plan:** Catalyst pushes predicates (`Filter`), column projections (`Project`), and constant folding down into the Iceberg scan (`BatchScan`) so only required Parquet columns and row groups are fetched from Google Cloud Storage.
3. **Physical Plan & Tungsten Whole-Stage CodeGen (`WholeStageCodegen`):** Adjacent deterministic operators (`Filter`, `Project`, `HashAggregate`, `vector_to_array`) are fused into a single dynamically compiled Java bytecode loop operating directly on **Tungsten `UnsafeRow` off-heap binary memory**. This eliminates virtual function dispatch, CPU cache misses, and JVM garbage collection pauses.

### 4.3 `SparseVector` vs. `DenseVector` Memory Layout & `vector_to_array`
In `pyspark.ml.linalg`, feature vectors use two physical layouts ([`01_vectors_matrices_and_shapes.ipynb`](../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb), [`08_hashing_and_similarity_sketches.ipynb`](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)):
- **`DenseVector`:** Contiguous `float64` array of length $d$, consuming $8d$ bytes of **raw coordinate payload** per row ($8d + 12$ bytes including the JVM array/object header in `Vector.compressed`).
- **`SparseVector`:** Compressed coordinate format `(size: int32, indices: int32[nnz], values: float64[nnz])`, consuming $4 + 12 \cdot \text{nnz}$ bytes of **raw coordinate payload** per row ($12 \cdot \text{nnz} + 28$ bytes including JVM headers in `Vector.compressed`). Spark's `Vector.compressed` chooses `SparseVector` whenever `12 * nnz + 28 < 8 * d + 12`—that is, whenever fewer than about **two-thirds** of entries are non-zero. On one-hot or TF-IDF features ($d = 262{,}144$, $\text{nnz} = 15$), `SparseVector` cuts payload memory from $2.09\text{ MB/row}$ to $184\text{ bytes/row}$ ($208\text{ bytes}$ with headers, an $\approx 10{,}000\times$ reduction).
- **Catalyst-Native `vector_to_array` & `array_to_vector` (`pyspark.ml.functions`):**
  Whenever downstream SQL, Iceberg tables, or BigQuery sinks require native `ARRAY<DOUBLE>` or `ARRAY<FLOAT>` columns (for example, extracting `probability[1]` or storing embeddings), never use a Python UDF. Calling `vector_to_array(F.col("probability"))` compiles into a native Catalyst expression (`VectorToArray`) that unpacks the `UnsafeRow` struct directly inside the JVM at full memory bandwidth.

## 5. GCP + Open Source Reference Architecture

On Google Cloud, Module `01` pairs **Managed Service for Apache Spark Runtime `3.0`** (Apache Spark `4.1.2`) with **BigLake Iceberg REST Catalogs** (`CREDENTIAL_MODE_VENDED_CREDENTIALS`). As shown in our empirical telemetry benchmark below (`../assets/01_spark_connect_catalyst_plan_memory.png`), decoupling the client via Spark Connect keeps the notebook or orchestrator process under **65 MB RSS** even across 500-stage feature pipelines, whereas legacy Py4J driver heaps cross the 2 GB OOM threshold at ~150 stages.

![Spark Connect Catalyst Plan and Driver Memory Profile](../assets/01_spark_connect_catalyst_plan_memory.png)

### Production Reference Topology (`01_spark_connect_and_pipelines`)
1. **5-Runtime Client Layer:** Identical `.ipynb` and `demo.py` code executes from Local `uv`, Consumer Google Colab, Colab Enterprise, Vertex AI Workbench, and BigQuery Studio.
2. **Step-0 Fail-Fast Auth & Preflight (`spark_ml_lab.preflight`):** Verifies Application Default Credentials (ADC), project syntax, Private Google Access subnet (`spark-snet-us-central1`), and live BigLake REST Catalog reachability (`https://biglake.googleapis.com/iceberg/v1/restcatalog/v1/config`) with zero `local[*]` fallback.
3. **Remote Spark Connect Session (`spark_ml_lab.sessions.get_spark_session`):** Attaches to an ephemeral or pre-warmed `ManagedSparkSession` (`runtime_version="3.0"`, `ttl=3600s`) pre-configured with three BigLake Iceberg catalogs (`public_lakehouse`, `nyc_taxi_iceberg`, and `project_lakehouse`).
4. **Leakage-Free Model Persistence:** Fitted `PipelineModel` artifacts are saved directly from the remote executors to `gs://my-project-id-lakehouse/models/module01_pipeline` and reloaded into fresh sessions as a `RemoteModelRef`.

## 6. Annotated Production Code Walkthrough

The following production template demonstrates the complete Module `01` lifecycle on Managed Spark `3.0`: temporal train/test partitioning (preventing lookahead leakage), distributed correlation auditing, leakage-free `Pipeline` construction (`Imputer` -> `StringIndexer` -> `TargetEncoder` -> `OneHotEncoder` -> `VectorAssembler` -> `StandardScaler` -> `LogisticRegression`), Catalyst-native probability extraction via `vector_to_array`, and GCS model persistence.

```python
from pyspark.ml import Pipeline, PipelineModel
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
from pyspark.ml.stat import Correlation, Summarizer
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from pyspark.sql import DataFrame, functions as F

from spark_ml_lab import get_spark_session, teardown_owner, verify_gcp_preflight


def build_leakage_free_pipeline(
    numeric_cols: list[str],
    high_card_col: str,
    low_card_col: str,
    label_col: str = "high_tip_label",
) -> Pipeline:
    """Construct a multi-stage pyspark.ml Pipeline with zero pre-split fitting."""
    imputed_cols = [f"{c}_imputed" for c in numeric_cols]

    # 1. Numeric median imputation (fitted strictly on training fold rows)
    imputer = Imputer(
        strategy="median",
        inputCols=numeric_cols,
        outputCols=imputed_cols,
    )

    # 2. Categorical indexing with explicit unseen-label guard ('keep')
    high_indexer = StringIndexer(
        inputCol=high_card_col,
        outputCol="high_card_idx",
        handleInvalid="keep",
    )
    low_indexer = StringIndexer(
        inputCol=low_card_col,
        outputCol="low_card_idx",
        handleInvalid="keep",
    )

    # 3. Empirical Bayes smoothed TargetEncoder for high-cardinality zone IDs
    target_encoder = TargetEncoder(
        inputCols=["high_card_idx"],
        outputCols=["high_card_te"],
        labelCol=label_col,
        targetType="binary",
        smoothing=10.0,
        handleInvalid="keep",
    )

    # 4. Sparse One-Hot Encoding for low-cardinality payment/rate codes
    ohe = OneHotEncoder(
        inputCols=["low_card_idx"],
        outputCols=["low_card_ohe"],
        handleInvalid="keep",
    )

    # 5. Hybrid Sparse/Dense VectorAssembler
    assembler = VectorAssembler(
        inputCols=[*imputed_cols, "high_card_te", "low_card_ohe"],
        outputCol="raw_features",
        handleInvalid="keep",
    )

    # 6. StandardScaler (withMean=False preserves sparsity when OHE dimensions are large)
    scaler = StandardScaler(
        inputCol="raw_features",
        outputCol="features",
        withMean=False,
        withStd=True,
    )

    # 7. ElasticNet regularized LogisticRegression
    clf = LogisticRegression(
        featuresCol="features",
        labelCol=label_col,
        maxIter=50,
        regParam=0.01,
        elasticNetParam=0.2,
    )

    return Pipeline(
        stages=[
            imputer,
            high_indexer,
            low_indexer,
            target_encoder,
            ohe,
            assembler,
            scaler,
            clf,
        ]
    )


def run_module01_reference_workflow() -> None:
    cfg = verify_gcp_preflight(check_live_apis=True)
    spark = get_spark_session(
        "lec01-spark-connect-pipelines",
        session_key="lec01-pipeline",
        runtime_version="3.0",
        owner_tag="module01",
        config=cfg,
    )

    # Load seeded BigLake Iceberg Silver table (zero local files)
    trips_df: DataFrame = (
        spark.read.format("iceberg")
        .load(f"`{cfg.biglake_catalog}`.silver.nyc_taxi_sample")
        .withColumn(
            "high_tip_label",
            F.when(F.col("tip_amount") >= 3.0, F.lit(1.0)).otherwise(F.lit(0.0)),
        )
    )

    # Temporal split at percentile timestamp boundary (NEVER randomSplit on time-series!)
    cutoff_ts = trips_df.selectExpr(
        "percentile_approx(pickup_datetime, 0.80) AS cutoff"
    ).collect()[0]["cutoff"]
    train_df = trips_df.filter(F.col("pickup_datetime") <= F.lit(cutoff_ts))
    test_df = trips_df.filter(F.col("pickup_datetime") > F.lit(cutoff_ts))

    pipeline = build_leakage_free_pipeline(
        numeric_cols=["trip_distance", "fare_amount", "passenger_count"],
        high_card_col="pickup_location_id",
        low_card_col="payment_type",
    )

    # Dispatches remotely via @try_remote_fit -> returns RemoteModelRef-backed PipelineModel
    fitted_model: PipelineModel = pipeline.fit(train_df)

    # Catalyst-native probability extraction via vector_to_array (zero Python UDF pickle!)
    scored_df = (
        fitted_model.transform(test_df)
        .withColumn("prob_array", vector_to_array(F.col("probability")))
        .withColumn("positive_prob", F.col("prob_array").getItem(1))
    )

    evaluator = BinaryClassificationEvaluator(
        labelCol="high_tip_label",
        rawPredictionCol="rawPrediction",
        metricName="areaUnderROC",
    )
    roc_auc = evaluator.evaluate(scored_df)
    print(f"Temporal Test ROC-AUC: {roc_auc:.4f}")

    # Persist PipelineModel directly from remote executors to GCS Lakehouse bucket
    model_uri = f"{cfg.lakehouse_bucket_uri}/models/lec01_taxi_tip_pipeline"
    fitted_model.write().overwrite().save(model_uri)
    reloaded_model = PipelineModel.load(model_uri)
    print(f"Reloaded PipelineModel stages: {len(reloaded_model.stages)}")

    teardown_owner("module01", config=cfg)
```

### Why Every Line Matters
- **Temporal Cutoff vs. `randomSplit`:** Using `percentile_approx(pickup_datetime, 0.80)` guarantees that `train_df` contains strictly historical trips ($\le t_{0.80}$) and `test_df` contains strictly future trips ($> t_{0.80}$). Calling `df.randomSplit([0.8, 0.2])` on transactional or time-series data allows trips from the same hour and weather surge to straddle train and test sets, inflating offline ROC-AUC while failing in production.
- **`handleInvalid="keep"` on Every Categorical Stage:** Production tables routinely contain unseen category levels at inference time. Leaving `handleInvalid="error"` (the legacy Spark default) causes scheduled batch scoring jobs to crash mid-flight when a new zone or merchant code appears.
- **`withMean=False` on High-Dimensional Sparse Vectors:** Centering a 100,000-dimensional sparse one-hot vector by subtracting the mean turns every zero entry into a non-zero float ($0 - \mu_j \neq 0$), exploding a 180-byte `SparseVector` into an 800-KB `DenseVector` and triggering executor `OutOfMemoryError`.

## 7. Distributed Failure Modes & "Break-It" Forensics

Across the four hands-on labs in Module `01`, you will intentionally trigger and remediate four high-severity production failure modes:

| Lab | Failure Mode ("Break-It at Scale") | Symptom / Exception Signature | Root Cause in Spark 4.x / Catalyst | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`01.1`** | Calling `spark.sparkContext` or `df.rdd.map(...)` on Spark Connect | `PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED] Attribute sparkContext is not supported in Spark Connect` | Spark Connect decouples the thin Python client from the remote driver JVM over gRPC; raw JVM and RDD handles are barred from crossing the wire. | Express transformations as Catalyst SQL/DataFrame plans, `mapInArrow`, or `pyspark.ml` estimators (`@try_remote_fit`); use Serverless Batches only for legacy `mllib` extraction (`04.4`). |
| **`01.2`** | Extracting vector elements via row-by-row `@F.udf` instead of `vector_to_array` | Stage duration spikes $8\times$–$15\times$; Spark UI shows `BatchEvalPython` dominating CPU time | Python UDFs serialize every `UnsafeRow` out of Tungsten off-heap memory over a local loopback socket via `pickle` into a Python worker subprocess. | Use `from pyspark.ml.functions import vector_to_array, array_to_vector` so unpacking executes inside JVM Whole-Stage CodeGen (`VectorToArray`). |
| **`01.3`** | Computing correlation matrix after dense centering on wide sparse features | Executor container killed with `java.lang.OutOfMemoryError: Java heap space` or `Direct buffer memory` | Centering (`withMean=True`) or densifying sparse indicator columns creates $O(n \cdot d)$ dense `float64` arrays across executors. | Keep `StandardScaler(withMean=False)` on sparse vectors, prune low-variance/collinear columns via `VarianceThresholdSelector` or `ChiSqSelector`, and aggregate via `Summarizer`. |
| **`01.4`** | Fitting `Imputer` / `TargetEncoder` before `train_test_split` or outside `Pipeline` | Artificially inflated offline validation AUC ($+0.06$ to $+0.12$ illusion) followed by severe production precision decay | Global pre-split `.fit(full_df)` leaks validation target rates and future quantiles into training rows and across all $K$ `CrossValidator` folds. | Split temporally first (`train_df`, `test_df`) and encapsulate every stateful preprocessor inside `Pipeline(stages=[...])` passed directly to `CrossValidator`. |

## 8. Architectural Decision Matrix

When designing a feature engineering and model training workflow on Google Cloud, use the quantitative decision matrix below to select between **Managed Spark (`pyspark.ml` Connect)**, **BigQuery ML (SQL)**, **BigFrames (`bigframes.ml`)**, and **Single-Node Scikit-Learn**:

| Architectural Dimension | Managed Spark 4.x (`pyspark.ml` Connect) | BigQuery ML (`CREATE MODEL`) | BigFrames (`bigframes.ml`) | Single-Node Scikit-Learn (`1.9+`) |
| :--- | :--- | :--- | :--- | :--- |
| **Optimal Data Volume** | $10\text{ GB}$ to $100+\text{ TB}$ across Iceberg, Delta, Parquet, and BigQuery | $1\text{ GB}$ to $50+\text{ TB}$ already resident in BigQuery tables/views | $1\text{ GB}$ to $10+\text{ TB}$ with Pandas/Scikit-Learn syntax over BigQuery | $< 5\text{ GB}$ fitting comfortably in a single VM's RAM |
| **Execution Engine** | Distributed JVM + Tungsten + Gluten/Velox C++ or Serverless L4 GPUs | BigQuery Dremel slots + Vertex AI managed training bridge | Compiles Python DataFrame/ML ops to BigQuery SQL + BQML | Single-host CPU threads (`joblib` / OpenMP) |
| **Sparse High-Dim Linear Algebra (`SparseVector`, LSH, ALS)** | **First-class native support** (`SparseVector`, `Summarizer`, `MinHashLSH`, blocked `ALS`) | Limited sparse vector manipulation in pure SQL | Delegates to BigQuery SQL arrays/models | Supported via `scipy.sparse` until host RAM saturates |
| **Multi-Stage Custom Pipelines & Cross-Validation** | **First-class** (`Pipeline`, `CrossValidator`, `TrainValidationSplit`, custom `Transformer` + `mapInArrow`) | Declarative `TRANSFORM(...)` clause + `HPARAM_TUNING_OBJECTIVES` | `bigframes.ml.pipeline.Pipeline` subset | **First-class** (`sklearn.pipeline.Pipeline`, `ColumnTransformer`) |
| **Client Memory Footprint** | **~45–65 MB** thin gRPC Spark Connect client (`RemoteModelRef`) | **< 50 MB** SQL client | **< 100 MB** Python client | **$3\times$–$5\times$ dataset size** in local RAM |
| **Typical Cost & Billing Model** | Dataproc Serverless DCU-seconds + DWS Flex Start GPUs (`ttl=3600s`, `\$0` when torn down) | BigQuery slot-hours or on-demand TB scanned | BigQuery slot-hours / bytes processed | Fixed Compute Engine / Workbench VM hourly rate |

## 9. Self-Check Review Questions & Official Documentation Links

### Self-Check Review Questions
1. **Spark Connect ML Internals:** Trace the exact execution path when `pipeline.fit(train_df)` and `fitted_model.transform(test_df)` are invoked on a `ManagedSparkSession` (`runtime_version="3.0"`). What roles do `@try_remote_fit`, `RemoteModelRef`, and `AttributeRelation` play, and why is `pyspark.ml.connect` deprecated in Apache Spark 4.x?
2. **Memory Layout Calculation:** A feature vector has dimension $d = 50{,}000$ with exactly $\text{nnz} = 12$ non-zero entries per row. Calculate the exact per-row payload size in bytes for `DenseVector` versus `SparseVector`. What happens to the memory footprint if you apply `StandardScaler(withMean=True, withStd=True)` to this vector?
3. **Empirical Bayes Target Encoding:** Using the formula $\hat{e}_c = \frac{n_c \bar{y}_c + m \cdot \bar{y}}{n_c + m}$, compute the encoded value for a new merchant category with $n_c = 3$ transactions, all of which were fraudulent ($\bar{y}_c = 1.0$), when the global fraud rate is $\bar{y} = 0.02$ and smoothing is set to $m = 17.0$. Why does this prevent tree split memorization?
4. **Catalyst Plan Inspection:** In `df.explain("formatted")`, what physical operator appears when you extract a vector element using a Python `@F.udf` versus `from pyspark.ml.functions import vector_to_array`, and how does each affect Tungsten `WholeStageCodegen`?

### Official Documentation References
- [Apache Spark 4.x Spark Connect Overview & Client-Server Architecture](https://spark.apache.org/docs/latest/spark-connect-overview.html)
- [Apache Spark Tuning & Memory Management Guide (`KryoSerializer` & Off-Heap)](https://spark.apache.org/docs/latest/tuning.html)
- [Google Cloud Managed Service for Apache Spark Interactive Sessions (`ManagedSparkSession`)](https://docs.cloud.google.com/dataproc-serverless/docs/guides/interactive-sessions)
- [Google Cloud BigLake Iceberg REST Catalog Overview](https://docs.cloud.google.com/biglake/docs/about-blms)
- [Apache Spark SQL Performance Tuning & Whole-Stage Code Generation](https://spark.apache.org/docs/latest/sql-performance-tuning.html)

### 6.4 Lesson-by-Lesson Implementation Map Across Module `01`

To connect the theoretical foundations in this chapter directly to the executable cloud assets in `01_spark_connect_and_pipelines`, the table below maps each of the four module lessons (`01.1` through `01.4`) to its primary Catalyst/ML primitives, BigLake Iceberg datasets, and production verification invariants:

| Lesson Directory | Core Spark 4.x & `pyspark.ml` Primitives | Input Lakehouse Tables | Key Verification Invariants |
| :--- | :--- | :--- | :--- |
| **`01.1_serverless_spark_connect_and_catalyst`** | `ManagedSparkSession` (`runtime_version="3.0"`), gRPC `ExecutePlanRequest`, `df.explain("formatted")`, `BatchScan`, `WholeStageCodegen`, AQE runtime plan inspection | `public_lakehouse.ml_datasets.penguins`, `nyc_taxi_iceberg.public_data.nyc_taxicab`, `project_lakehouse.silver.nyc_taxi_sample` | Remote Spark version `>= 4.1`; zero `local[*]` fallback; `spark.sparkContext` intentionally raises `[JVM_ATTRIBUTE_NOT_SUPPORTED]`; predicate pushdown visible in physical plan. |
| **`01.2_distributed_linalg_vectors_and_matrices`** | `Vectors.dense`, `Vectors.sparse`, `DenseVector`, `SparseVector`, `Matrices.dense`, `Matrices.sparse`, `vector_to_array`, `array_to_vector` | `project_lakehouse.silver.nyc_taxi_sample`, `project_lakehouse.gold.customer_order_features` | `Vector.compressed` selects `SparseVector` when `12 * nnz + 28 < 8 * d + 12` (fewer than ~two-thirds non-zero); `vector_to_array` compiles to native `VectorToArray` without `BatchEvalPython`. |
| **`01.3_distributed_statistics_correlation_and_hypothesis_testing`** | `Summarizer.metrics("mean", "variance", "count", "normL1", "normL2")`, `Correlation.corr(..., "pearson" / "spearman")`, `ChiSquareTest.test`, `KolmogorovSmirnovTest.test` | `project_lakehouse.silver.penguins_curated`, `project_lakehouse.silver.bikeshare_trips` | Single-pass tree-aggregated `Summarizer` matches exact multi-column moments; degrees of freedom and $p$-values verified against analytical chi-square distribution. |
| **`01.4_leakage_free_ml_pipelines_and_encoders`** | `Pipeline`, `PipelineModel`, `Imputer`, `StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `StandardScaler`, `RobustScaler`, `VectorAssembler`, `SQLTransformer`, `QuantileDiscretizer` | `project_lakehouse.silver.nyc_taxi_sample`, `project_lakehouse.silver.ecommerce_orders` | Temporal percentile split precedes `.fit()`; `RemoteModelRef` and `AttributeRelation` propagate `ml_attr` metadata lazily; GCS model save/load round-trip matches predictions within $10^{-9}$. |

### 6.5 Deep Dive: Formatting and Inspecting Physical Plans (`df.explain("formatted")`)

When debugging a distributed feature pipeline over Spark Connect, calling `scored_df.explain("formatted")` returns a two-part diagnostic dump from the remote driver without materializing data rows:

```text
== Physical Plan ==
* Project (6)
+- * Project (5)
   +- * Filter (4)
      +- * ColumnarToRow (3)
         +- BatchScan project_lakehouse.silver.nyc_taxi_sample (2)
            +- RemoteModelRef[uuid=m-8f3a19c2, stage=PipelineModel_49a1] (1)

(1) RemoteModelRef
Arguments: Server-cached PipelineModel (8 stages: ImputerModel, StringIndexerModel x2, TargetEncoderModel, OneHotEncoderModel, VectorAssembler, StandardScalerModel, LogisticRegressionModel)

(2) BatchScan project_lakehouse.silver.nyc_taxi_sample
Output [6]: [pickup_datetime#10, trip_distance#11, fare_amount#12, passenger_count#13, pickup_location_id#14, payment_type#15]
PushedFilters: [IsNotNull(pickup_datetime), GreaterThan(pickup_datetime, 2026-06-01 00:00:00)]
RuntimeFilters: []

(3) ColumnarToRow [codegen id : 1]
Input [6]: [pickup_datetime#10, trip_distance#11, fare_amount#12, passenger_count#13, pickup_location_id#14, payment_type#15]

(4) Filter [codegen id : 1]
Input [6]: [pickup_datetime#10, trip_distance#11, fare_amount#12, passenger_count#13, pickup_location_id#14, payment_type#15]
Condition : (isnotnull(pickup_datetime#10) AND (pickup_datetime#10 > 2026-06-01 00:00:00))

(5) Project [codegen id : 1]
Output [3]: [trip_distance#11, rawPrediction#84, probability#85]

(6) Project [codegen id : 1]
Output [2]: [trip_distance#11, vector_to_array(probability#85, float64)[1] AS positive_prob#92]
```

Notice three critical physical plan markers in the formatted output above:
1. **`[codegen id : 1]` (`*` prefix on operators 3, 4, 5, and 6):** Confirms that `ColumnarToRow`, `Filter`, linear algebra scoring, and `vector_to_array` are fused into a single Tungsten `WholeStageCodegen` stage (`id : 1`) with zero intermediate heap allocation or Python worker round-trip.
2. **`PushedFilters` inside `BatchScan`:** Confirms that the temporal split predicate (`pickup_datetime > cutoff_ts`) was pushed down into the BigLake Iceberg manifest and Parquet row-group reader, skipping historical data files entirely before decompression.
3. **Absence of `BatchEvalPython` or `ArrowEvalPython`:** Confirms that every stage in the `PipelineModel` and post-scoring probability extraction runs natively inside the executor JVM.

### 6.6 Worked Solutions to Self-Check Review Questions

#### Solution 1 — Spark Connect ML Dispatch Path
When `pipeline.fit(train_df)` is invoked on a remote `ManagedSparkSession`:
1. The `@try_remote_fit` decorator intercepts `_fit()`, serializes the `Pipeline` stages and the unresolved `train_df` logical plan into a `pb2.MlCommand(fit=...)` message, and sends it over gRPC to `SparkConnectMLHandler` on the remote driver.
2. Each estimator stage fits sequentially on the cluster, caches the resulting `PipelineModel` in the session's `MLCache`, and returns a `RemoteModelRef` UUID to the Python client.
3. When `fitted_model.transform(test_df)` is called, the client constructs an `AttributeRelation` logical plan node referencing the `RemoteModelRef` UUID and `test_df` relation, preserving `ml_attr` column metadata lazily.
4. `pyspark.ml.connect` is deprecated in Spark 4.x because standard `pyspark.ml.*` classes now dispatch natively over Spark Connect via `@try_remote_fit` and execute inside the distributed JVM rather than spawning slower Python worker processes.

#### Solution 2 — `DenseVector` vs. `SparseVector` Memory Footprint
For $d = 50{,}000$ and $\text{nnz} = 12$:
- **`DenseVector` payload (raw coordinates only):** $8 \times d = 8 \times 50{,}000 = 400{,}000\text{ bytes}$ ($\approx 390.6\text{ KB/row}$; $400{,}012\text{ bytes}$ with `Vector.compressed` JVM header $8d + 12$).
- **`SparseVector` payload (raw coordinates only):** $4\text{ bytes (size)} + 4 \times 12\text{ bytes (int32 indices)} + 8 \times 12\text{ bytes (float64 values)} = 4 + 48 + 96 = 148\text{ bytes/row}$ ($172\text{ bytes}$ under `Vector.compressed`'s $12 \cdot \text{nnz} + 28$ header rule—over a $2{,}300\times$ memory reduction).
- If `StandardScaler(withMean=True, withStd=True)` is applied, subtracting a non-zero mean $\bar{x}_j \neq 0$ from every zero coordinate converts all $49{,}988$ zeros into $-\bar{x}_j / \sigma_j \neq 0$, forcing `DenseVector` allocation ($400\text{ KB/row}$) and causing immediate executor OOM on large batches. Always set `withMean=False` when scaling high-dimensional sparse vectors.

#### Solution 3 — Empirical Bayes `TargetEncoder` Shrinkage
Given $n_c = 3$, $\bar{y}_c = 1.0$, global fraud rate $\bar{y} = 0.02$, and smoothing $m = 17.0$:
$$\hat{e}_c = \frac{n_c \bar{y}_c + m \cdot \bar{y}}{n_c + m} = \frac{3(1.0) + 17.0(0.02)}{3 + 17.0} = \frac{3.0 + 0.34}{20.0} = \frac{3.34}{20.0} = \mathbf{0.1670}$$
Instead of assigning the extreme value $1.0000$ to a noisy 3-transaction category (which would cause a decision tree or linear model to predict near-certain fraud for every future transaction from that merchant), shrinkage pulls the estimate to $0.1670$—elevated above the $0.02$ baseline to reflect the 3 observed fraud events, yet strongly regularized against small-sample variance.

#### Solution 4 — Physical Operator Comparison (`@F.udf` vs. `vector_to_array`)
- A Python `@F.udf` inserts a `BatchEvalPython` physical operator that breaks `WholeStageCodegen` into separate before/after codegen stages and pipes every row over a loopback socket using Python `pickle`.
- `vector_to_array(F.col("probability"))` compiles into a Catalyst native `Project [vector_to_array(probability, float64)]` expression that stays fused inside `WholeStageCodegen` (`* Project`), operating directly on off-heap Tungsten `UnsafeRow` memory at gigabytes per second.

### 6.7 Spark Connect & ML Pipeline Property Quick-Reference

The table below summarizes the essential Spark Connect, Catalyst, and memory tuning properties applied across Module `01`:

| Property Key | Recommended Value | Engineering Purpose |
| :--- | :--- | :--- |
| `spark.sql.adaptive.enabled` | `true` | Enables Adaptive Query Execution (AQE) for dynamic partition coalescing and join re-optimization during pipeline stages. |
| `spark.sql.execution.arrow.pyspark.enabled` | `true` | Accelerates summary DataFrame collection (`.toPandas()`) and `mapInArrow` transfers using zero-copy Apache Arrow record batches. |
| `spark.sql.execution.arrow.maxRecordsPerBatch` | `10000` | Bounds Arrow batch size so wide feature tables do not exceed direct buffer memory limits during serialization. |
| `spark.connect.grpc.arrow.maxBatchSize` | `4194304` | Caps individual gRPC Arrow message frames at 4 MB to avoid HTTP/2 frame size errors on high-dimensional vectors. |
| `spark.serializer` | `org.apache.spark.serializer.KryoSerializer` | Compresses internal shuffle and tree-aggregation buffers (`Summarizer`, `LogisticRegression`, `RandomForestClassifier`). |
| `spark.dataproc.session.ttl` | `3600s` | Enforces an automatic 1-hour idle termination ceiling on interactive `ManagedSparkSession` clusters as a FinOps safety net. |
