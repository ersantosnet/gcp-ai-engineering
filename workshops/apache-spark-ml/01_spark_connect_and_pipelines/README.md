# Module 01 — Spark Connect 4.x Architecture, Distributed Linear Algebra, Statistics & Leakage-Free ML Pipelines

> **Module Scope:** **4 Cloud-Native Lessons (`01.1`–`01.4`)** · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Storage:** BigLake Iceberg REST Catalogs (`public_lakehouse` & writable `project_lakehouse`) + Cloud Storage (`gs://my-project-id-spark-staging`) · **Zero Local JVM Fallback**

## 💡 Executive Overview

Module 01 establishes the architectural, mathematical, and software-engineering foundation for distributed machine learning on **Apache Spark 4.x** and **Google Cloud Managed Service for Apache Spark**.

In legacy Spark 2.x/3.x environments, Python notebooks ran heavyweight driver JVMs locally (`Py4J` bridge + `SparkContext`), tightly coupling client memory to cluster execution and encouraging brittle anti-patterns such as driver-side `.toPandas()` pulls, Python UDF vector manipulation, multi-pass exploratory queries, and full-dataset feature fitting prior to train/test splitting.

In **Apache Spark 4.x on Google Cloud**, every interactive notebook and CLI script connects as a thin gRPC client (`ManagedSparkSession` over **Spark Connect**) to ephemeral **Dataproc Serverless** executors backed by **BigLake Iceberg REST Catalogs** (`CREDENTIAL_MODE_VENDED_CREDENTIALS`). This module walks from the gRPC wire protocol (`01.1`) through Catalyst and Tungsten distributed linear algebra (`01.2`), single-pass statistical hypothesis testing (`01.3`), and leakage-free `pyspark.ml.Pipeline` engineering with Cloud Storage persistence (`01.4`).

## 🏗️ Module 01 Cloud-Native Architecture

```mermaid
flowchart TB
    subgraph ClientPlane["5-Runtime Thin Client Plane (Local uv / Colab / Enterprise / Workbench / BQ Studio)"]
        NB["Lesson Notebooks & CLI Scripts<br/>(01.1 - 01.4 demo.ipynb / demo.py / solution.py)"]
        Lab["spark_ml_lab Runtime Library<br/>(verify_gcp_preflight + get_spark_session + fcntl.flock Ledger)"]
    end

    subgraph ConnectPlane["Apache Spark 4.x gRPC Spark Connect Control Plane (Managed Spark 3.0)"]
        gRPC["HTTP/2 gRPC Logical Plan Stream<br/>(Unresolved Relation & Expression Protobufs)"]
        Cat["Catalyst Optimizer & Whole-Stage CodeGen<br/>(Logical Analysis -> Physical Plan -> UnsafeRow)"]
        Cache["Server-Side ML ModelCache<br/>(Remote Estimator Fit & Transformer Pushdown)"]
    end

    subgraph ComputePlane["Serverless Distributed Executor Plane (us-central1 PGA Subnet)"]
        Linalg["01.2 Distributed Linear Algebra<br/>(DenseVector / SparseVector / array_to_vector)"]
        Stat["01.3 Single-Pass Statistical Engine<br/>(Summarizer / Correlation / ChiSquareTest / KS)"]
        Pipe["01.4 Leakage-Free ML Pipeline<br/>(Temporal Split -> Imputer -> TargetEncoder -> RobustScaler)"]
    end

    subgraph StoragePlane["Open Lakehouse & Artifact Persistence Plane"]
        PubIce["Zero-Cost Public BigLake Iceberg<br/>(public_lakehouse.ml_datasets.penguins)"]
        ProjIce["Writable Medallion BigLake Iceberg<br/>(project_lakehouse.silver.penguins_curated)"]
        GCS["Cloud Storage ML Artifact Bucket<br/>(PipelineModelMLWritable Parquet & Metadata)"]
    end

    NB --> Lab --> gRPC --> Cat
    Cat --> Cache
    Cat --> Linalg
    Cat --> Stat
    Cat --> Pipe
    PubIce --> Linalg
    ProjIce --> Stat
    ProjIce --> Pipe
    Pipe --> GCS
```

## 📚 Module 01 Lesson Map (`01.1` – `01.4`)

Each lesson directory contains a comprehensive `>= 150`-line conceptual `README.md`, a 5-badge 8-stage executed `demo.ipynb` notebook (including Stage 5 **"💥 Break-It at Scale"**), a headless-safe `demo.py` script, a fast-failing `exercise.py` stub (`status == "EXERCISE_STUB"`), and a complete `solution.py`.

| Lesson | Topic & Engineering Focus | Primary `pyspark.ml` & Cloud APIs | Official Spark ML Docs Coverage |
| :--- | :--- | :--- | :--- |
| **[`01.1`](./01.1_spark_connect_and_serverless_architecture/README.md)** | **Spark Connect gRPC & Serverless Architecture** | `get_spark_session`, `build_spark_properties`, `Pipeline`, `VectorAssembler`, `StandardScaler`, `LogisticRegression` | Spark Connect gRPC & Managed Spark `3.0` |
| **[`01.2`](./01.2_catalyst_tungsten_and_distributed_linalg/README.md)** | **Catalyst, Tungsten & Distributed Linear Algebra** | `Vector`, `DenseVector`, `SparseVector`, `Vectors`, `Matrix`, `DenseMatrix`, `SparseMatrix`, `Matrices`, `array_to_vector`, `vector_to_array` | **9 / 9** `pyspark.ml.linalg.*` & `ml-linalg-guide.html` URLs |
| **[`01.3`](./01.3_distributed_statistical_testing_and_eda/README.md)** | **Distributed Statistical Testing & Single-Pass EDA** | `Summarizer`, `SummaryBuilder`, `Correlation`, `ChiSquareTest`, `KolmogorovSmirnovTest`, `MultivariateGaussian` | **7 / 7** `pyspark.ml.stat.*` & `ml-statistics.html` URLs |
| **[`01.4`](./01.4_leakage_free_ml_pipelines_and_persistence/README.md)** | **Leakage-Free ML Pipelines & Cloud Persistence** | `Estimator`, `Transformer`, `Pipeline`, `PipelineModel`, `Imputer`, `TargetEncoder`, `RobustScaler`, `StandardScaler`, `OneHotEncoder`, `MLWritable` | **57 / 57** `ml-pipeline.html`, `ml-features.html`, `param.*`, `util.*` & `feature.*` URLs |

## 🗂️ Direct Artifact Index by Lesson

The table below provides direct relative links to every runnable notebook and Python script in Module 01:

| Lesson ID | Lesson Guide (`README.md`) | 5-Badge Cloud Notebook (`demo.ipynb`) | Headless CLI Demo (`demo.py`) | Learner Stub (`exercise.py`) | Reference Solution (`solution.py`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`01.1`** | [`README.md`](./01.1_spark_connect_and_serverless_architecture/README.md) | [`demo.ipynb`](./01.1_spark_connect_and_serverless_architecture/demo.ipynb) | [`demo.py`](./01.1_spark_connect_and_serverless_architecture/demo.py) | [`exercise.py`](./01.1_spark_connect_and_serverless_architecture/exercise.py) | [`solution.py`](./01.1_spark_connect_and_serverless_architecture/solution.py) |
| **`01.2`** | [`README.md`](./01.2_catalyst_tungsten_and_distributed_linalg/README.md) | [`demo.ipynb`](./01.2_catalyst_tungsten_and_distributed_linalg/demo.ipynb) | [`demo.py`](./01.2_catalyst_tungsten_and_distributed_linalg/demo.py) | [`exercise.py`](./01.2_catalyst_tungsten_and_distributed_linalg/exercise.py) | [`solution.py`](./01.2_catalyst_tungsten_and_distributed_linalg/solution.py) |
| **`01.3`** | [`README.md`](./01.3_distributed_statistical_testing_and_eda/README.md) | [`demo.ipynb`](./01.3_distributed_statistical_testing_and_eda/demo.ipynb) | [`demo.py`](./01.3_distributed_statistical_testing_and_eda/demo.py) | [`exercise.py`](./01.3_distributed_statistical_testing_and_eda/exercise.py) | [`solution.py`](./01.3_distributed_statistical_testing_and_eda/solution.py) |
| **`01.4`** | [`README.md`](./01.4_leakage_free_ml_pipelines_and_persistence/README.md) | [`demo.ipynb`](./01.4_leakage_free_ml_pipelines_and_persistence/demo.ipynb) | [`demo.py`](./01.4_leakage_free_ml_pipelines_and_persistence/demo.py) | [`exercise.py`](./01.4_leakage_free_ml_pipelines_and_persistence/exercise.py) | [`solution.py`](./01.4_leakage_free_ml_pipelines_and_persistence/solution.py) |

## 🧮 Mathematical & Engineering Contracts Enforced in Module 01

1. **Decoupled gRPC Client-Server Execution (`01.1`):**
   Every client action transmits an unresolved logical plan $P_{\text{logical}}$ of size $O(|P|)$ bytes over HTTP/2 gRPC rather than shipping dataset partitions of size $O(N \cdot d)$ across the network:
   $$T_{\text{total}} = T_{\text{gRPC}}(|P_{\text{logical}}|) + T_{\text{Catalyst}} + \frac{N \cdot d}{B_{\text{executors}}} \ll \frac{N \cdot d}{B_{\text{client-egress}}}$$
   All runnable code uses standard public `pyspark.ml` APIs (`from pyspark.ml import Pipeline`, `from pyspark.ml.feature import ...`) while avoiding deprecated `pyspark.ml.connect` client-only prototypes and forbidden direct JVM driver calls.
2. **Exact Sparse vs. Dense Vector Memory Crossover (`01.2`):**
   In Tungsten and `pyspark.ml.linalg`, a $d$-dimensional `DenseVector` consumes $8d$ bytes of payload (`float64`), whereas a `SparseVector` with $\text{nnz}$ non-zero entries consumes $4 \cdot \text{nnz}$ (`int32` indices) $+ 8 \cdot \text{nnz}$ (`float64` values) $+ 4$ bytes:
   $$\text{Bytes}_{\text{sparse}}(\text{nnz}) < \text{Bytes}_{\text{dense}}(d) \iff 12 \cdot \text{nnz} + 4 < 8d \iff \frac{\text{nnz}}{d} < \frac{2}{3} - \frac{1}{3d} \approx 0.6667$$
   Conversions between SQL `ARRAY<DOUBLE>` columns and `VectorUDT` columns use C++/Tungsten-backed `array_to_vector` and `vector_to_array` rather than Python UDFs.
3. **Single-Pass Distributed Moment & Hypothesis Testing (`01.3`):**
   `Summarizer.metrics("mean", "variance", "std", "count", "numNonZeros", "min", "max", "normL1", "normL2")` computes all vector moments in a single distributed tree-aggregation pass over `project_lakehouse.silver.penguins_curated`, paired with `Correlation.corr`, `ChiSquareTest.test`, `KolmogorovSmirnovTest.test`, and `MultivariateGaussian`.
4. **Zero-Leakage Temporal/Stratified Split Prior to `Pipeline.fit(train_df)` (`01.4`):**
   Data-dependent estimators (`Imputer`, `StringIndexer`, `TargetEncoder`, `RobustScaler`, `StandardScaler`) must compute their sufficient statistics ($\hat{\mu}_{\text{train}}$, $\hat{\sigma}_{\text{train}}$, smoothed target posteriors) exclusively on `train_df` **after** splitting:
   $$\hat{\theta}_{\text{pipeline}} = \text{Pipeline.fit}(D_{\text{train}}), \qquad \hat{Y}_{\text{test}} = \hat{\theta}_{\text{pipeline}}.\text{transform}(D_{\text{test}})$$

## 🛡️ Module 01 Production Checklist & Performance Guardrails

| Guardrail ID | Architectural Invariant | Anti-Pattern to Avoid | Verification Mechanism |
| :--- | :--- | :--- | :--- |
| **`G-01.1`** | Public `pyspark.ml` over Spark Connect gRPC (`sc://`) | Private `pyspark.ml.connect.*` imports or direct JVM driver handles | Public `pyspark.ml` import check + `01.1/demo.py` Stage 5 |
| **`G-01.2`** | Native Catalyst `array_to_vector` & `vector_to_array` | Python `@F.udf` over `VectorUDT` (`BatchEvalPython` barrier) | Physical plan `_explain_string()` inspection (`*(1) Project`) |
| **`G-01.3`** | Single-pass `Summarizer` & null-safe `Correlation` | Multi-pass per-column `.agg()` or `handleInvalid="keep"` `NaN` propagation | `01.3/demo.py` & `solution.py` single-pass `pyspark.ml.stat` assertions |
| **`G-01.4`** | Split `train_df, test_df` strictly before `.fit(train_df)` | Fitting `Imputer` or `TargetEncoder` on unsplit DataFrames | `01.4/demo.py` pre-fit split ordering (`split_idx < first_fit_idx`) |

## 🚀 Quickstart & Verification Commands

Before running Module 01, ensure you have completed [`00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb) (see [`infra/README.md`](../infra/README.md) and [`pyproject.toml`](../pyproject.toml)):

```bash
# 1. Execute any lesson CLI demo or reference solution on Managed Spark 3.0
uv run --directory workshops/apache-spark-ml python \
  01_spark_connect_and_pipelines/01.1_spark_connect_and_serverless_architecture/demo.py

# 2. Verify all 4 Module 01 notebooks (5 badges, executed outputs, zero hygiene leaks)
python3 tools/check_notebooks.py --require-executed \
  workshops/apache-spark-ml/01_spark_connect_and_pipelines

# 3. Validate Markdown, MathJax/KaTeX equations, GFM tables, Mermaid diagrams, and links
python3 tools/check_markdown.py workshops/apache-spark-ml/01_spark_connect_and_pipelines
python3 tools/check_links.py workshops/apache-spark-ml/01_spark_connect_and_pipelines
```

## 🔗 Companion Reference Hub Files

- **Textbook Chapter:** `lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md`
- **Architecture Blueprint:** `architectures/01_spark_connect_ml_and_catalyst_execution_topology.md`
- **CLI & Config Cheatsheet:** `cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md`
- **RDD `mllib` to Spark 4.x `pyspark.ml` Migration Matrix:** `cheatsheets/06_mllib_to_spark4_migration.md`
