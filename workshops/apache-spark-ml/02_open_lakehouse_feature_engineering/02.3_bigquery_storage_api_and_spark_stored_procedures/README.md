# Lesson 02.3 — BigQuery Storage Read/Write API, Spark Stored Procedures & Dimensionality Reduction

> **Module 02 · Open Lakehouse & Feature Engineering at Scale**
> **Cloud Runtime:** Managed Service for Apache Spark Runtime `3.0` (`ManagedSparkSession` over Spark Connect gRPC) + BigQuery Studio Spark Stored Procedures (`OPTIONS(engine='SPARK', runtime_version='2.2')`)
> **Lakehouse & Warehouse Assets:** `` `project_lakehouse`.silver.ecommerce_orders ``, `` `project_lakehouse`.gold.customer_order_features ``, and BigQuery `my-project-id.spark_ml_workshop.customer_order_features`

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Architect zero-copy column projection and predicate pushdown pipelines over the **BigQuery Storage Read API** (`readDataFormat="ARROW"`) and commit curated feature tables back via the **BigQuery Storage Write API** (`writeMethod="direct"` vs `writeMethod="indirect"`).
2. Author and validate **BigQuery Apache Spark Stored Procedures** (`CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS(engine='SPARK')`) while enforcing strict parameter type contracts (avoiding unsupported `NUMERIC`/`BIGNUMERIC` procedure signature parameters).
3. Eliminate near-zero variance noise, high-cardinality dimension explosion, and collinearity before model fitting using distributed `pyspark.ml.feature` estimators and transformers (`VarianceThresholdSelector`, `UnivariateFeatureSelector`, `ChiSqSelector`, `FeatureHasher`, `Interaction`, `QuantileDiscretizer`, and `PCA`).
4. Prevent target and distributional data leakage by executing all statistical selector `.fit()` and Gramian SVD (`PCA.fit()`) operations strictly on the training split (`train_df`).

## 2. End-to-End Architecture: BigQuery Storage APIs & Spark Stored Procedures

The diagram below traces how an enterprise feature engineering workflow bridges **BigLake Iceberg (`project_lakehouse`)** and **BigQuery (`spark_ml_workshop`)** using parallel Arrow streams and server-side Spark Stored Procedures.

```mermaid
flowchart LR
    subgraph Storage["Unified Google Cloud Storage & Warehouse Layer"]
        BQRaw["BigQuery Table<br/>spark_ml_workshop.customer_order_features"]
        IceRaw["BigLake Iceberg v2 Table<br/>project_lakehouse.silver.ecommerce_orders"]
    end

    subgraph ReadAPI["High-Throughput BigQuery Storage Read API"]
        ArrowStreams["Parallel gRPC ReadRows Streams<br/>(Apache Arrow Serialization + Column & Filter Pushdown)"]
    end

    subgraph SparkPipeline["Managed Spark 4.x Leakage-Free Feature Selection Pipeline"]
        Split["Deterministic Train / Eval Split<br/>randomSplit([0.8, 0.2], seed=42)"]
        Discretize["QuantileDiscretizer (handleInvalid='keep')<br/>+ FeatureHasher & Interaction"]
        VarSel["VarianceThresholdSelector<br/>(Prune Near-Constant Columns)"]
        StatSel["UnivariateFeatureSelector / ChiSqSelector<br/>(ANOVA F-Test & Chi-Squared Hypothesis Tests)"]
        PCARed["Distributed PCA (k Principal Components)<br/>Gramian Matrix SVD Orthogonal Projection"]
    end

    subgraph WriteAPI["BigQuery Storage Write API & Stored Procedure Governance"]
        DirectWrite["Storage Write API (writeMethod='direct')<br/>Committed Stream Append / Overwrite"]
        SparkProc["BigQuery Spark Stored Procedure<br/>WITH CONNECTION spark-lakehouse-conn<br/>OPTIONS(engine='SPARK', runtime_version='2.2')"]
    end

    BQRaw --> ArrowStreams
    IceRaw --> Split
    ArrowStreams --> Split
    Split --> Discretize --> VarSel --> StatSel --> PCARed
    PCARed --> DirectWrite
    SparkProc --> ArrowStreams
    SparkProc --> DirectWrite
```

## 3. Deep Dive: BigQuery Storage Read API vs. Storage Write API

When Apache Spark reads from or writes to BigQuery via the `spark-bigquery-connector`, data bypasses standard REST query pagination and flows directly over parallel gRPC streams managed by the **BigQuery Storage API**.

### 3.1 Storage Read API (`spark.read.format("bigquery")`)
1. **Parallel Arrow Stream Allocation:** The driver calls `CreateReadSession`, which partitions the underlying BigQuery Capacitor storage blocks into $M$ parallel streams (`maxParallelism`). Each Spark executor reads its assigned stream directly in **Apache Arrow** columnar binary format (`readDataFormat="ARROW"`), eliminating JSON/text deserialization overhead.
2. **Column Projection Pushdown:** Only columns referenced in the Spark logical plan are materialized in the `ReadSession` schema, cutting network egress bytes proportionally to $k_{\text{projected}} / d_{\text{total}}$.
3. **Predicate Pushdown (`filter`):** Standard comparison and nullity filters (such as `order_item_count IS NOT NULL AND order_item_count > 0`) are pushed directly into the `ReadSession.read_options.row_restriction` clause before Arrow batches leave BigQuery storage.

### 3.2 Storage Write API (`writeMethod="direct"` vs. `writeMethod="indirect"`)

Comparing the two write execution paths helps teams balance transactional latency against GCS staging requirements:

| Attribute | Direct Storage Write (`writeMethod="direct"`) | Indirect GCS Load (`writeMethod="indirect"`) |
| :--- | :--- | :--- |
| **Data Path** | Executors stream Arrow/Proto records directly to BigQuery Storage Write API (`AppendRows` gRPC streams) and commit atomically | Executors write temporary Parquet/Avro files to `temporaryGcsBucket` (`gs://my-project-id-spark-staging`) and trigger a BigQuery Load Job |
| **Temporary Bucket Required?** | No intermediate GCS data files written during the commit path | **Mandatory** (`spark.datasource.bigquery.temporaryGcsBucket` must be configured) |
| **Latency & Throughput** | Lowest end-to-end latency for micro-batches and medium-to-large feature tables | Higher fixed job-scheduling overhead; advantageous for multi-terabyte bulk batch loads |
| **Quota & Cost Profile** | Consumes BigQuery Storage Write API throughput quotas | Uses standard BigQuery batch `LOAD` job slots (`\$0` batch load ingestion fee, plus temporary GCS I/O) |

## 4. BigQuery Apache Spark Stored Procedures (`OPTIONS(engine='SPARK')`)

BigQuery Studio allows data teams to encapsulate distributed PySpark feature pipelines inside SQL-callable stored procedures governed by BigQuery IAM and Cloud Resource Connections:

```sql
CREATE OR REPLACE PROCEDURE `my-project-id.spark_ml_workshop.sp_curate_customer_order_features`(
  source_table STRING,
  target_table STRING,
  top_k_features INT64
)
WITH CONNECTION `my-project-id.us.spark-lakehouse-conn`
OPTIONS(
  engine='SPARK',
  runtime_version='2.2',
  properties=[
    ("spark.sql.adaptive.enabled", "true"),
    ("spark.sql.adaptive.coalescePartitions.enabled", "true")
  ]
)
LANGUAGE PYTHON AS R'''
# PySpark body executed on Managed Service for Apache Spark Serverless
''';
```

### Critical Production Guardrails for Spark Stored Procedures
1. **Parameter Type Restrictions (`NUMERIC` / `BIGNUMERIC` Forbidden):** BigQuery Spark Stored Procedures do **not** support `NUMERIC` or `BIGNUMERIC` data types in the `CREATE OR REPLACE PROCEDURE (...)` parameter list. Always declare procedure arguments using `STRING`, `INT64`, `FLOAT64`, or `BOOL`, and cast decimal columns inside the PySpark DataFrame or pass thresholds as `FLOAT64`/`STRING`.
2. **Explicit Cloud Resource Connection:** Never use `connection_id => 'DEFAULT'` in production deployments. Always bind the procedure to an explicit regional connection resource (`` `my-project-id.us.spark-lakehouse-conn` ``) whose service account holds `roles/bigquery.dataEditor`, `roles/bigquery.readSessionUser`, and `roles/biglake.viewer`.
3. **Single-Quote Raw Delimiter Hygiene (`R''' ... '''`):** When embedding inline Python inside SQL scripts validated by automated SQL linters (`tools/bq_dry_run.py`), enclose the Python body in `R''' ... '''` and use double quotes (`"..."`) for all Python string literals inside the procedure body so single-quote SQL scanners never split statements prematurely on Python parentheses or semicolons.

## 🧠 Intuition First

### Feature Hashing & Bucket Sizing (`FeatureHasher` & `Interaction`)

- **What it does:** Maps arbitrary categorical strings and numeric columns into a fixed-width sparse vector via `MurmurHash3` (`seed=42`) without building a driver-side vocabulary dictionary, while `Interaction` computes explicit pairwise feature crosses.
- **Why you care:** Unbounded IDs (`merchant_id`, `sku_id`) exhaust driver heap inside `StringIndexer`, whereas setting `numFeatures` too small folds unrelated categories into the same hash bucket and biases linear weights.
- **Knob to turn:** `numFeatures` on `FeatureHasher` (default `2**18 = 262,144`; raise to `2**20` above ~50k distinct keys). Note two Spark 4.x behaviors: `MurmurHash3` has no measurable non-power-of-two modulo skew, and PySpark's `FeatureHasher` is **unsigned** (colliding tokens add `+1.0`, unlike `sklearn.feature_extraction.FeatureHasher(alternate_sign=True)` where `±1` signs cancel collision bias on average).
- **Python intuition:**
  ```python
  bucket_idx = murmurhash3_32(f"{col}={val}", seed=42) % num_features  # Spark unsigned +1.0
  prob_share_bucket = 1.0 - (1.0 - 1.0 / num_features) ** (n_distinct - 1)
  ```
- **Worked example:** Hashing `1,000` distinct features into `2**18` (`262,144`) buckets carries an `85.2%` chance of at least one collision overall, yet only `~3.8` features (`0.38%`) share an occupied bucket; for `100,000` features, `16.8%` collide in `2**18` buckets versus `4.6%` in `2**20`.
- **Go deeper:** [Hashing and similarity sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)

### Quantile Binning & Multiple-Testing Feature Selection (`QuantileDiscretizer`, `VarianceThresholdSelector`, `UnivariateFeatureSelector` & `ChiSqSelector`)

- **What it does:** Bins heavy-tailed continuous columns using mergeable quantile sketches, drops near-constant features, and filters remaining candidates via ANOVA `F` or chi-square p-values corrected for multiple testing.
- **Why you care:** Screening `1,000` pure-noise features at raw `p < 0.05` lets `~50` false discoveries slip through, and fitting discretizers or selectors before `randomSplit` leaks test-set signal.
- **Knob to turn:** Fit every selector strictly on `train_df`, discretize continuous inputs with `QuantileDiscretizer(numBuckets=10, relativeError=0.001, handleInvalid="keep")` before `ChiSqSelector`, and set `selectionMode="fdr"` (Benjamini–Hochberg false discovery rate) or `"fwe"` (Bonferroni) on `UnivariateFeatureSelector` instead of unadjusted `"fpr"` on wide tables.
- **Python intuition:**
  ```python
  # Benjamini-Hochberg (selectionMode="fdr") cutoff across m candidate features:
  p_sorted = np.sort(p_values)
  bh_keep = p_sorted <= selection_threshold * (np.arange(1, len(p_sorted) + 1) / len(p_sorted))
  ```
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Relationships, correlation, and leakage (`01/04`)](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb)

### Distributed Gramian `PCA` (`PCA` & `PCAModel`)

- **What it does:** Aggregates the $d \times d$ training covariance matrix in one `treeAggregate` pass and projects correlated columns onto the top $k$ orthogonal eigenvectors.
- **Why you care:** Collinear spend and frequency columns destabilize downstream linear solvers, while `RowMatrix` covariance aggregation only fits driver memory when input width $d$ stays moderate (`d <= 4,096` to `65,535`).
- **Knob to turn:** Standardize mixed-unit columns (`StandardScaler`) before `PCA.fit(train_df)` so raw dollar amounts do not drown out ratios, and choose `k` so `PCAModel.explainedVariance.toArray().sum() >= 0.85`.
- **Formula:**
  $$\text{ExplainedVariance}(k) = \frac{\sum_{m=1}^{k} \lambda_m}{\sum_{j=1}^{d} \lambda_j}$$
- **Python intuition:**
  ```python
  X_c = X_train - X_train.mean(axis=0, keepdims=True)
  eigvals, _ = np.linalg.eigh((X_c.T @ X_c) / (len(X_train) - 1))
  explained_share = float(eigvals[::-1][:k].sum() / eigvals.sum())
  ```
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Dimensionality reduction (`03/03`)](../../../../learning/03-unsupervised-learning/03_dimensionality_reduction_pca_tsne_umap.ipynb)

## 6. Official Apache Spark ML Documentation References

Every feature selection, hashing, discretization, and dimensionality reduction class covered in Lesson `02.3` links directly to the official Apache Spark 4.x Python API documentation:

| # | Component / Class | Role in High-Cardinality BigQuery & Lakehouse Pipelines | Official Apache Spark 4.x Documentation |
| :- | :--- | :--- | :--- |
| 1 | `ChiSqSelector` | Chi-Squared independence test selector for categorical features & labels | [pyspark.ml.feature.ChiSqSelector](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ChiSqSelector.html) |
| 2 | `ChiSqSelectorModel` | Fitted Chi-Squared feature selection transformer | [pyspark.ml.feature.ChiSqSelectorModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ChiSqSelectorModel.html) |
| 3 | `FeatureHasher` | Stateless MurmurHash3 projection of multi-column high-cardinality features | [pyspark.ml.feature.FeatureHasher](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.FeatureHasher.html) |
| 4 | `Interaction` | Explicit multiplicative feature cross transformer across numeric/one-hot vectors | [pyspark.ml.feature.Interaction](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Interaction.html) |
| 5 | `PCA` | Distributed Principal Component Analysis estimator via Gramian / SVD | [pyspark.ml.feature.PCA](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PCA.html) |
| 6 | `PCAModel` | Fitted orthogonal projection transformer (`pc` matrix & `explainedVariance`) | [pyspark.ml.feature.PCAModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PCAModel.html) |
| 7 | `QuantileDiscretizer` | Approximate Greenwald-Khanna quantile binning estimator (`handleInvalid="keep"`) | [pyspark.ml.feature.QuantileDiscretizer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.QuantileDiscretizer.html) |
| 8 | `UnivariateFeatureSelector` | Unified ANOVA F-test / Chi-Squared / FPR / FDR / FWE statistical selector | [pyspark.ml.feature.UnivariateFeatureSelector](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.UnivariateFeatureSelector.html) |
| 9 | `UnivariateFeatureSelectorModel` | Fitted `selectedFeatures` projection transformer | [pyspark.ml.feature.UnivariateFeatureSelectorModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.UnivariateFeatureSelectorModel.html) |
| 10 | `VarianceThresholdSelector` | Near-zero variance filter removing quasi-constant storage columns | [pyspark.ml.feature.VarianceThresholdSelector](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VarianceThresholdSelector.html) |
| 11 | `VarianceThresholdSelectorModel` | Fitted variance-threshold pruning model | [pyspark.ml.feature.VarianceThresholdSelectorModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VarianceThresholdSelectorModel.html) |

### Additional Google Cloud Documentation
- [BigQuery Spark Stored Procedures (`CREATE PROCEDURE ... OPTIONS(engine='SPARK')`)](https://docs.cloud.google.com/bigquery/docs/spark-procedures)
- [Using the Spark BigQuery Connector with Managed Service for Apache Spark](https://docs.cloud.google.com/bigquery/docs/use-spark)
- [BigQuery Storage Read API Overview](https://docs.cloud.google.com/bigquery/docs/reference/storage)

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`02.3_bigquery_storage_api_and_spark_stored_procedures.ipynb`](02.3_bigquery_storage_api_and_spark_stored_procedures.ipynb) | 5-badge, 8-stage interactive cloud notebook with Stage 5 Break-It diagnostics and sanitized outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio |
| [`spark_feature_selection_proc.sql`](spark_feature_selection_proc.sql) | Production BigQuery Python Spark Stored Procedure (`OPTIONS(engine='SPARK')`) | `python3 tools/bq_dry_run.py workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/spark_feature_selection_proc.sql` |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI pipeline (`Storage Read API` + `UnivariateFeatureSelector` + `ChiSqSelector` + `PCA`) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for leakage-free BigQuery + Spark feature selection | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/solution.py --dry-run` |

## 8. Production Troubleshooting & Stage 5 Break-It Playbook

### 8.1 Diagnosing BigQuery Spark Stored Procedure Failures
When authoring or debugging `CREATE OR REPLACE PROCEDURE ... OPTIONS(engine='SPARK')` in BigQuery Studio or Cloud Build CI/CD, consult the diagnostic checklist below:

| Failure Symptom / BigQuery Error | Root Cause | Concrete Remediation |
| :--- | :--- | :--- |
| `Syntax error: Unexpected string literal` inside `AS R''' ... '''` | Unescaped single quotes (`'...'`) inside the Python body prematurely close or corrupt the SQL raw string literal | Use double quotes (`"..."`) exclusively inside the Python body of `spark_feature_selection_proc.sql` |
| `Invalid value for parameter type: NUMERIC is not supported for Spark procedures` | BigQuery Spark procedures only map `STRING`, `INT64`, `FLOAT64`, `BOOL`, and `ARRAY`/`STRUCT` across the Python bridge | Declare thresholds and currency parameters as `FLOAT64` or `STRING` in the procedure signature |
| `Failed to write to BigQuery: Temporary GCS bucket is required for indirect writes` | Indirect Avro/Parquet load jobs (`writeMethod="indirect"`) require a writable staging bucket | Pass `.option("writeMethod", "direct")` to stream via BigQuery Storage Write API or set `.option("temporaryGcsBucket", cfg.gcs_staging_bucket)` |
| `VarianceThresholdSelector` throws `IllegalArgumentException: varianceThreshold must be non-negative` | Negative `varianceThreshold` or un-assembled scalar columns passed to `featuresCol` | Assemble numeric features with `VectorAssembler(handleInvalid="keep")` first and ensure `varianceThreshold >= 0.0` |
| `ChiSqSelector` selects uninformative high-cardinality ID columns | Continuous floating-point features were passed directly into `ChiSqSelector` without discretization | Discretize continuous columns with `QuantileDiscretizer(numBuckets=10, handleInvalid="keep")` before running `ChiSqSelector`, or use `UnivariateFeatureSelector` with `featureType="continuous"` |

### 8.2 Verifying Zero Data Leakage in Feature Selection & PCA
1. **Split Before Fitting:** Always partition into `train_df` and `test_df` (with a fixed `seed=42`) before calling `.fit()` on `QuantileDiscretizer`, `VarianceThresholdSelector`, `UnivariateFeatureSelector`, `ChiSqSelector`, or `PCA`.
2. **Inspect Fitted Model Metadata:**
   - `VarianceThresholdSelectorModel.selectedFeatures`: Verify that near-constant columns (such as a constant `country_code = 1` column) are excluded.
   - `UnivariateFeatureSelectorModel.selectedFeatures` & `ChiSqSelectorModel.selectedFeatures`: Confirm that top-$k$ indices match the expected statistical signal columns on `train_df`.
   - `PCAModel.explainedVariance`: Sum the vector components and verify that cumulative explained variance meets your downstream dimensionality budget (typically $\ge 0.85$).

