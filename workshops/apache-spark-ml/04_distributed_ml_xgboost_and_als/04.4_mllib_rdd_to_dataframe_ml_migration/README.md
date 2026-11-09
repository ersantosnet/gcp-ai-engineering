# Lesson 04.4 — Legacy `pyspark.mllib` RDD to Spark 4.x `pyspark.ml` DataFrame Migration & `np.allclose` Parity Verification

> **Module 04 · Distributed Classical ML, L4 GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration**
> **Cloud Runtimes:** Managed Service for Apache Spark Serverless Batch (`submit_serverless_batch` for legacy non-Connect `pyspark.mllib` RDD extraction) and `ManagedSparkSession` (`Runtime 3.0`, `Apache Spark 4.1.2` Spark Connect for `pyspark.ml` DataFrame pipelines)
> **Lakehouse Assets:** `` `project_lakehouse`.silver.nyc_taxi_sample `` and `` `project_lakehouse`.gold.mllib_migration_parity_audit ``
> **Companion Reference Hubs:** [`../../cheatsheets/06_mllib_to_spark4_migration.md`](../../cheatsheets/06_mllib_to_spark4_migration.md) · [`../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [`../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) · [`../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Explain why legacy **`pyspark.mllib`** RDD estimators (`LogisticRegressionWithLBFGS`, `RidgeRegressionWithSGD`, `RandomForest.trainClassifier`, `ALS.trainImplicit`, `KMeans.train`) cannot run over **`ManagedSparkSession` (Spark Connect)** gRPC clients (`[JVM_ATTRIBUTE_NOT_SUPPORTED]` on low-level RDD context attributes) and must execute inside non-Connect **Serverless Spark Batches** (`submit_serverless_batch`) during migration cutovers.
2. Convert legacy **`pyspark.mllib.linalg.Vectors`** and **`LabeledPoint`** structures into Spark 4.x **`pyspark.ml.linalg.Vectors`** DataFrame columns (`features`, `label`) without Python driver round-trips.
3. Map legacy `pyspark.mllib` regularization, intercept, and standardization settings to their exact **`pyspark.ml`** DataFrame `Estimator` / `Pipeline` equivalents so that both engines optimize the identical mathematical loss function.
4. Prove regression-free production cutover by asserting coefficient, intercept, and out-of-fold probability parity between the legacy Serverless Batch `pyspark.mllib` baseline and the `ManagedSparkSession` `pyspark.ml` pipeline using **`numpy.allclose(..., rtol=1e-4, atol=1e-4)`**.

For the complete 110-URL legacy `pyspark.mllib` API mapping table, see [`../../cheatsheets/06_mllib_to_spark4_migration.md`](../../cheatsheets/06_mllib_to_spark4_migration.md).

## 2. Architecture: Dual-Engine Serverless Batch (`pyspark.mllib`) → Spark Connect (`pyspark.ml`) Cutover

```mermaid
flowchart LR
    subgraph Iceberg["Shared BigLake Iceberg Snapshot"]
        Snap["`project_lakehouse`.silver.nyc_taxi_sample<br/>Pinned Snapshot ID s_0 (Deterministic Train/Test)"]
    end

    subgraph LegacyBatch["Legacy Plane: Serverless Batch (submit_serverless_batch)"]
        MllibJob["Non-Connect JVM Driver + Executor RDDs<br/>pyspark.mllib.regression.LabeledPoint<br/>& pyspark.mllib.linalg.Vectors"]
        MllibWeights["Baseline Weights w_mllib, b_mllib<br/>& Test Probabilities p_mllib (GCS JSON)"]
        MllibJob --> MllibWeights
    end

    subgraph ModernConnect["Modern Plane: ManagedSparkSession (Spark Connect 4.x)"]
        MLPipe["Catalyst DataFrame Pipeline<br/>VectorAssembler + StandardScaler + LogisticRegression"]
        MLWeights["Spark Connect Weights w_ml, b_ml<br/>& Test Probabilities p_ml (RemoteModelRef)"]
        MLPipe --> MLWeights
    end

    subgraph ParityGate["Automated Cutover Gate (numpy.allclose)"]
        Gate["np.allclose(w_mllib, w_ml, rtol=1e-4, atol=1e-4)<br/>np.allclose(p_mllib, p_ml, rtol=1e-4, atol=1e-4)"]
    end

    Snap --> LegacyBatch & ModernConnect
    MllibWeights & MLWeights --> Gate
```

## 3. Mathematical Formulation of `pyspark.mllib` vs. `pyspark.ml` Numerical Equivalence

### 3.1 Aligning Regularization Scaling & Feature Standardization
Legacy `pyspark.mllib.classification.LogisticRegressionWithLBFGS` and modern `pyspark.ml.classification.LogisticRegression` use the same distributed L-BFGS optimizer, but differ in two default conventions that must be aligned for exact weight parity:

1. **Intercept Default:** `LogisticRegressionWithLBFGS.train(..., intercept=False)` defaults to no intercept unless `addIntercept(True)` is enabled on the optimizer, whereas `pyspark.ml.classification.LogisticRegression(fitIntercept=True)` includes an intercept $b$ by default (and leaves $b$ unpenalized).
2. **Internal Feature Standardization (`standardization=True`):** `pyspark.ml` standardizes each column $j$ internally by sample standard deviation $\hat{\sigma}_j$ during L-BFGS optimization so penalty $\lambda$ is scale-invariant, then transforms weights back to original feature units ($\hat{w}_j = \tilde{w}_j / \hat{\sigma}_j$). To obtain identical weights $\mathbf{w}_{\text{mllib}}$ and $\mathbf{w}_{\text{ml}}$, either pre-standardize features with `StandardScaler(withMean=True, withStd=True)` and set `standardization=False` in both engines, or match the exact effective regularization parameter $\lambda$ on standardized inputs.

Under aligned configuration over a pinned Iceberg snapshot (`VERSION AS OF s_0`), both solvers converge to the unique strictly convex global minimizer $(\mathbf{w}^*, b^*)$ of:

$$\mathcal{J}(\mathbf{w}, b) = \frac{1}{N} \sum_{i=1}^N \ln\left( 1 + \exp\left( -y_i^\pm (\mathbf{w}^\top \mathbf{x}_i + b) \right) \right) + \frac{\lambda}{2} \lVert \mathbf{w} \rVert_2^2$$

### 3.2 Component-Wise `numpy.allclose` Parity Condition
Let $\mathbf{w}_{\text{mllib}}, \mathbf{w}_{\text{ml}} \in \mathbb{R}^d$ denote the learned weight vectors and $\hat{\mathbf{p}}_{\text{mllib}}, \hat{\mathbf{p}}_{\text{ml}} \in [0, 1]^{N_{\text{test}}}$ denote the predicted probabilities on held-out test trips. The cutover gate `np.allclose(a, b, rtol=1e-4, atol=1e-4)` passes if and only if for every coordinate $j$:

$$\left\lvert a_j - b_j \right\rvert \le \text{atol} + \text{rtol} \cdot \left\lvert b_j \right\rvert = 10^{-4} + 10^{-4} \left\lvert b_j \right\rvert$$

### Worked Numerical Example (`3x3` Weight & Probability Parity Verification)
Consider a 3-feature tip-propensity logistic regression model (`trip_distance`, `fare_amount`, `passenger_count`) evaluated across both engines with $\text{rtol} = 10^{-4}$ and $\text{atol} = 10^{-4}$:

| Parameter / Prediction Coordinate | Legacy `pyspark.mllib` (Serverless Batch) $a_j$ | Modern `pyspark.ml` (`ManagedSparkSession`) $b_j$ | Absolute Difference $\lvert a_j - b_j \rvert$ | Allowed Threshold $10^{-4} + 10^{-4}\lvert b_j \rvert$ | `np.allclose` Gate Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Weight $w_1$ (`trip_distance`)** | $+0.842105$ | $+0.842112$ | $7.00 \times 10^{-6}$ | $1.8421 \times 10^{-4}$ | **PASS** |
| **Weight $w_2$ (`fare_amount`)** | $+1.193402$ | $+1.193394$ | $8.00 \times 10^{-6}$ | $2.1934 \times 10^{-4}$ | **PASS** |
| **Test Trip #1 Probability $\hat{p}_1$** | $0.784512$ | $0.784519$ | $7.00 \times 10^{-6}$ | $1.7845 \times 10^{-4}$ | **PASS** |

## 4. `pyspark.mllib` RDD to Spark 4.x `pyspark.ml` Migration Mapping Matrix

| Legacy `pyspark.mllib` Component (Non-Connect Batch Only) | Modern Spark 4.x `pyspark.ml` Replacement (Spark Connect Compatible) | Key Migration Contract |
| :--- | :--- | :--- |
| `pyspark.mllib.linalg.DenseVector` / `SparseVector` | `pyspark.ml.linalg.DenseVector` / `SparseVector` (`Vectors.dense`, `Vectors.sparse`) | Convert via `Vectors.dense(mllib_vec.toArray())` or `VectorAssembler` over DataFrame columns |
| `pyspark.mllib.regression.LabeledPoint(label, features)` | DataFrame columns `label: DoubleType` and `features: VectorUDT` | Eliminates Python object serialization overhead via Tungsten `UnsafeRow` |
| `pyspark.mllib.classification.LogisticRegressionWithLBFGS` | `pyspark.ml.classification.LogisticRegression` | Supports ElasticNet (`elasticNetParam`), multinomial softmax, and `@try_remote_fit` over Spark Connect |
| `pyspark.mllib.classification.SVMWithSGD` | `pyspark.ml.classification.LinearSVC` | Replaces manual step-size SGD decay with OWL-QN quasi-Newton hinge optimization |
| `pyspark.mllib.regression.{LinearRegressionWithSGD, RidgeRegressionWithSGD, LassoWithSGD}` | `pyspark.ml.regression.LinearRegression(elasticNetParam=...)` | Closed-form Weighted Least Squares (`"normal"`) or quasi-Newton `"l-bfgs"` |
| `pyspark.mllib.tree.RandomForest` / `GradientBoostedTrees` | `pyspark.ml.classification.{RandomForestClassifier, GBTClassifier}` | Integrates seamlessly inside `pyspark.ml.Pipeline` and `CrossValidator` |
| `pyspark.mllib.recommendation.ALS` | `pyspark.ml.recommendation.ALS(coldStartStrategy="drop")` | DataFrame-native `recommendForAllUsers(k)` and `coldStartStrategy="drop"` |
| `pyspark.mllib.clustering.{KMeans, BisectingKMeans, GaussianMixture, LDA, PowerIterationClustering}` | `pyspark.ml.clustering.{KMeans, BisectingKMeans, GaussianMixture, LDA, PowerIterationClustering}` | Catalyst DataFrame column inputs (`featuresCol`, `srcCol`, `dstCol`) and `ClusteringEvaluator` |
| `pyspark.mllib.fpm.{FPGrowth, PrefixSpan}` | `pyspark.ml.fpm.{FPGrowth, PrefixSpan}` | DataFrame array columns (`itemsCol`, `sequenceCol`) and `FPGrowthModel.transform()` |
| `pyspark.mllib.evaluation.{BinaryClassificationMetrics, MulticlassMetrics, RegressionMetrics, RankingMetrics}` | `pyspark.ml.evaluation.{BinaryClassificationEvaluator, MulticlassClassificationEvaluator, RegressionEvaluator, RankingEvaluator}` | Pluggable directly into `CrossValidator` and `TrainValidationSplit` |

### 4.1 Execution Plane & Memory Layout Comparison (`pyspark.mllib` RDD vs. `pyspark.ml` DataFrame)

| Architectural Dimension | Legacy `pyspark.mllib` (RDD API) | Modern Spark 4.x `pyspark.ml` (DataFrame API) |
| :--- | :--- | :--- |
| **Client-Server Protocol** | Requires monolithic JVM driver (`SparkContext`); incompatible with Spark Connect (`[JVM_ATTRIBUTE_NOT_SUPPORTED]`) | Native **Spark Connect** gRPC + Apache Arrow client-server execution (`ManagedSparkSession`) |
| **In-Memory Representation** | Boxed JVM/Python objects (`LabeledPoint`, pickled `DenseVector`) with high GC overhead | Tungsten binary `UnsafeRow` and Arrow columnar batches (Lightning Engine / Gluten C++ acceleration) |
| **Pipeline Composition** | Manual procedural Python glue code chaining RDD `.map()` transformations | Declarative `pyspark.ml.Pipeline` stages serialized atomically to `gs://` via `PipelineModel.write()` |
| **Hyperparameter Tuning** | Custom outer Python `for` loops launching sequential RDD jobs | Parallel `CrossValidator(parallelism=4, collectSubModels=False)` and `TrainValidationSplit` |
| **Cloud Execution Target** | Non-Connect **Serverless Spark Batch** (`submit_serverless_batch`) during legacy baseline extraction | Interactive **`ManagedSparkSession`** (Runtime `3.0`) and production Serverless Spark workloads |

### 4.2 Five-Step Production Cutover Checklist

1. **Pin the BigLake Iceberg Training & Evaluation Snapshot (`VERSION AS OF s_0`):**
   - Lock the input table snapshot so both the legacy `pyspark.mllib` batch job and the modern `pyspark.ml` pipeline read identical rows in deterministic order.
2. **Extract the Legacy `pyspark.mllib` Baseline via Serverless Batch (`submit_serverless_batch`):**
   - Because `ManagedSparkSession` runs over Spark Connect where low-level RDD attributes are unsupported, submit the legacy `pyspark.mllib` baseline extractor as a non-Connect Serverless Spark Batch (`build_serverless_batch_spec`) and persist the reference weights $\mathbf{w}_{\text{mllib}}$, intercept $b_{\text{mllib}}$, and test-set probabilities $\hat{\mathbf{p}}_{\text{mllib}}$ to Cloud Storage.
3. **Translate Vector & Feature Transformations to `pyspark.ml`:**
   - Replace `pyspark.mllib.linalg.Vectors` and `LabeledPoint` constructions with `VectorAssembler`, `StandardScaler`, and `pyspark.ml.linalg.Vectors` (`convert_mllib_vector_to_ml`).
4. **Align Solver Hyperparameters (`fitIntercept`, `standardization`, `regParam`, `elasticNetParam`, `tol`):**
   - Match intercept inclusion, feature standardization scaling, and L1/L2 penalty conventions so both solvers optimize the exact same convex objective $\mathcal{J}(\mathbf{w}, b)$.
5. **Enforce the Automated `numpy.allclose` Cutover Gate:**
   - Assert `np.allclose(w_mllib, w_ml, rtol=1e-4, atol=1e-4)` and `np.allclose(p_mllib, p_ml, rtol=1e-4, atol=1e-4)` before promoting the `pyspark.ml.PipelineModel` artifact to production.

## 5. Stage 5 — 💥 Break-It at Scale: Spark Connect RDD Access Prohibition & Unaligned Regularization Drift

In **Stage 5**, we demonstrate two critical migration pitfalls:
1. Attempting to access legacy RDD execution primitives on a Spark Connect `ManagedSparkSession` client—which is prohibited by the gRPC/Arrow decoupled architecture and must instead be submitted via `submit_serverless_batch` (or refactored directly to a `pyspark.ml` DataFrame `Pipeline`).
2. Comparing a legacy `pyspark.mllib` model trained with `intercept=False` against a `pyspark.ml.LogisticRegression(fitIntercept=True)` model, showing how `np.allclose` immediately flags the coefficient drift ($\max \lvert w_{\text{mllib}} - w_{\text{ml}} \rvert = 0.214 > 10^{-4}$) before the unaligned model can reach production.

| Migration Anti-Pattern | Observed Symptom / Error | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **Calling `spark.sparkContext` on Spark Connect** | `PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED]` | Spark Connect decouples the thin Python gRPC client from the remote driver JVM | Use `spark.createDataFrame` + `pyspark.ml` pipelines on `ManagedSparkSession`, or run legacy RDD scripts via `submit_serverless_batch` |
| **Mixing `pyspark.mllib.linalg` with `pyspark.ml` Estimators** | `IllegalArgumentException: requirement failed: Column features must be of type org.apache.spark.ml.linalg.VectorUDT` | `pyspark.mllib.linalg.VectorUDT` and `pyspark.ml.linalg.VectorUDT` have distinct Catalyst UDT class bindings | Convert vectors via `convert_mllib_vector_to_ml` (`pyspark.ml.linalg.Vectors.dense` / `Vectors.sparse`) |
| **Mismatched `fitIntercept` or `standardization` Flags** | `np.allclose` parity gate fails ($\max \lvert \Delta w \rvert > 10^{-4}$) | `mllib` defaults to `intercept=False`; `pyspark.ml` defaults to `fitIntercept=True, standardization=True` | Explicitly align `fitIntercept` and feature standardization across both engines |

## 6. Official Migration & Reference Documentation

- **Workshop `pyspark.mllib` to Spark 4.x `pyspark.ml` Complete 110-URL Migration Cheatsheet:** [`../../cheatsheets/06_mllib_to_spark4_migration.md`](../../cheatsheets/06_mllib_to_spark4_migration.md)
- [Google Cloud Managed Service for Apache Spark — Submitting Serverless PySpark Batches](https://docs.cloud.google.com/dataproc-serverless/docs/guides/batch)
- [Apache Spark 4.x Spark Connect Overview & Client-Server Architecture](https://spark.apache.org/docs/latest/spark-connect-overview.html)

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`04.4_mllib_rdd_to_dataframe_ml_migration.ipynb`](04.4_mllib_rdd_to_dataframe_ml_migration.ipynb) | 5-badge, 8-stage interactive cloud notebook covering `submit_serverless_batch` `pyspark.mllib` baseline, `ManagedSparkSession` `pyspark.ml` translation, and `np.allclose` parity | Open in Colab / Colab Enterprise / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script verifying `pyspark.mllib` to `pyspark.ml` vector conversion, `submit_serverless_batch` spec construction, and `np.allclose` parity | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for `mllib` to `pyspark.ml` vector conversion, Serverless Batch spec, and `np.allclose` parity check | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/solution.py --dry-run` |

## 8. Key Engineering Takeaways

1. **Isolate Legacy `pyspark.mllib` RDD Workloads inside Serverless Spark Batches (`submit_serverless_batch`):** Because Spark Connect (`ManagedSparkSession`) forbids direct `SparkContext` RDD manipulation by design, legacy `pyspark.mllib` jobs run cleanly as non-Connect Serverless Batches during migration cutover.
2. **Convert `pyspark.mllib.linalg.Vector` Instances to `pyspark.ml.linalg.Vector`:** Always normalize dense and sparse feature vectors into `pyspark.ml.linalg` before feeding Spark 4.x DataFrame estimators.
3. **Gate Every Migration Cutover with `numpy.allclose(rtol=1e-4, atol=1e-4)`:** Verifying parameter and prediction equivalence against a pinned BigLake Iceberg snapshot guarantees zero silent model drift during production cutover.

## 9. Dual-Engine Migration Cutover Verification & FinOps Teardown Checklist

| Cutover Gate | Verification Call / Assertion | Acceptance Criterion |
| :--- | :--- | :--- |
| **1. Vector Conversion Fidelity** | `convert_mllib_vector_to_ml(mllib_dense)` & `convert_mllib_vector_to_ml(mllib_sparse)` | Exact coordinate preservation (`np.allclose(mllib_vec.toArray(), ml_vec.toArray(), rtol=1e-7, atol=1e-7)`) |
| **2. Legacy Serverless Batch Spec** | `build_serverless_batch_spec(cfg, main_python_file_uri=..., batch_id=...)` | Valid Dataproc Serverless `Batch` payload submitted via `submit_serverless_batch(cfg, owner=...)` |
| **3. Coefficient & Intercept Parity** | `np.allclose(w_mllib, w_ml, rtol=1e-4, atol=1e-4)` | `True` across all $d$ feature weights and intercept $b$ |
| **4. Test-Set Probability Parity** | `np.allclose(p_mllib, p_ml, rtol=1e-4, atol=1e-4)` | `True` across all held-out evaluation records ($\max \lvert \Delta p \rvert \le 10^{-4}$) |
| **5. Resource Teardown** | `teardown_owner("04_4_mllib_to_ml_migration")` + `list_resources(owner=...)` | `len(list_resources(owner="04_4_mllib_to_ml_migration")) == 0` |


