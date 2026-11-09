# Lesson 04.2 — GPU-Accelerated XGBoost (`SparkXGBClassifier`) on Managed Spark L4 GPUs & Isotonic Calibration

> **Module 04 · Distributed Classical ML, L4 GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `3.0` (`dataproc.tier=premium`, `spark.dataproc.executor.resource.accelerator.type=l4`, `spark.dynamicAllocation.enabled=false`)
> **Lakehouse Assets:** `` `project_lakehouse`.silver.nyc_taxi_sample ``, `` `project_lakehouse`.gold.trip_tip_propensity_features ``, and [`../../assets/04_distributed_gpu_xgboost_calibration_curve.png`](../../assets/04_distributed_gpu_xgboost_calibration_curve.png)
> **Companion Reference Hubs:** [`../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [`../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) · [`../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Provision NVIDIA L4 GPU executors on **Managed Service for Apache Spark Serverless** (`enable_l4_gpu=True`: `spark.dataproc.executor.compute.tier="premium"`, `spark.dataproc.executor.resource.accelerator.type="l4"`, `spark.executor.resource.gpu.amount="1"`, `spark.task.resource.gpu.amount="1"`, `spark.dynamicAllocation.enabled="false"`).
2. Train distributed GPU-accelerated gradient-boosted trees with **`xgboost.spark.SparkXGBClassifier`** and **`SparkXGBRegressor`** (`tree_method="hist"`, `device="cuda"`, `num_workers=N`) over Spark **Barrier Execution Mode** and the **Rabit AllReduce** communicator without passing forbidden `objective` or `nthread` keyword overrides.
3. Calibrate raw boosted-tree probabilities using distributed Pool-Adjacent-Violators **`IsotonicRegression`** to minimize Expected Calibration Error ($\text{ECE}$) and Brier Score on imbalanced classification tasks.
4. Evaluate models across the complete **`pyspark.ml.evaluation`** suite (`Evaluator`, `BinaryClassificationEvaluator`, `MulticlassClassificationEvaluator`, `MultilabelClassificationEvaluator`, `RegressionEvaluator`, `ClusteringEvaluator`, and `RankingEvaluator`).

## 2. Architecture: Barrier Execution Mode, Rabit AllReduce & L4 GPU `QuantileDMatrix`

```mermaid
flowchart TB
    subgraph Client["Spark Connect / Batch Driver (spark_ml_lab)"]
        Config["build_spark_properties(enable_l4_gpu=True)<br/>spark.dynamicAllocation.enabled=false<br/>accelerator.type=l4, gpu.amount=1"]
        XGBSpec["SparkXGBClassifier / SparkXGBRegressor<br/>(tree_method='hist', device='cuda', num_workers=2)"]
        Config --> XGBSpec
    end

    subgraph BarrierStage["Spark Barrier Execution Stage (Gang-Scheduled L4 GPU Workers)"]
        Tracker["Driver Rabit Tracker<br/>(Ephemeral Ring Topology Coordinator)"]
        W0["L4 GPU Executor 0 (24 GB VRAM)<br/>CUDA QuantileDMatrix (256 bins)<br/>First/Second-Order Gradient G_j, H_j"]
        W1["L4 GPU Executor 1 (24 GB VRAM)<br/>CUDA QuantileDMatrix (256 bins)<br/>First/Second-Order Gradient G_j, H_j"]
        Tracker <--> W0 & W1
        W0 <-->|"Rabit AllReduce Histogram Sync"| W1
    end

    subgraph PostCal["Post-Training Calibration & Evaluation"]
        Iso["IsotonicRegression PAVA Calibrator<br/>Monotonic Step Function m_1 <= ... <= m_B"]
        Eval["pyspark.ml.evaluation Suite<br/>Binary (AUC-PR / ROC), Multiclass, Regression"]
        Iso --> Eval
    end

    XGBSpec --> BarrierStage --> PostCal
```

## 3. Mathematical Formulation: Second-Order Gradient Histograms & PAVA Calibration

### 3.1 Second-Order Taylor Expansion & Rabit AllReduce Split Gain
At boosting round $t$, XGBoost minimizes the second-order Taylor approximation of the regularized empirical loss over $N$ distributed records:

$$\tilde{\mathcal{L}}^{(t)} = \sum_{i=1}^N \left[ g_i f_t(\mathbf{x}_i) + \frac{1}{2} h_i f_t^2(\mathbf{x}_i) \right] + \gamma T + \frac{1}{2} \lambda \sum_{j=1}^T w_j^2$$

where $g_i = \partial_{\hat{y}^{(t-1)}} \ell(y_i, \hat{y}_i^{(t-1)})$ and $h_i = \partial^2_{\hat{y}^{(t-1)}} \ell(y_i, \hat{y}_i^{(t-1)})$ are the first- and second-order point gradients. For a fixed tree structure with instance set $I_j$ in leaf $j$, the optimal leaf weight $w_j^*$ and split gain $\mathcal{G}_{\text{split}}$ are:

$$w_j^* = -\frac{\sum_{i \in I_j} g_i}{\sum_{i \in I_j} h_i + \lambda} = -\frac{G_j}{H_j + \lambda}, \qquad \mathcal{G}_{\text{split}} = \frac{1}{2} \left[ \frac{G_L^2}{H_L + \lambda} + \frac{G_R^2}{H_R + \lambda} - \frac{(G_L + G_R)^2}{H_L + H_R + \lambda} \right] - \gamma$$

On NVIDIA L4 GPUs (`tree_method="hist"`, `device="cuda"`), each worker compresses its partition into a 256-bin GPU `QuantileDMatrix` and synchronizes only the $(G_{\text{bin}}, H_{\text{bin}})$ histogram arrays across workers via **Rabit AllReduce** ($O(d \cdot B)$ network traffic independent of row count $N$).

### 3.2 Distributed Pool-Adjacent-Violators (`IsotonicRegression`) & Calibration Metrics
Boosted tree ensembles often exhibit systematic probability distortion near $0$ and $1$. Given raw validation probability scores $\hat{p}_i$ and binary labels $y_i \in \lbrace 0, 1 \rbrace$, `IsotonicRegression` solves the monotonic quadratic program:

$$\min_{\hat{m}_1 \le \hat{m}_2 \le \dots \le \hat{m}_N} \sum_{i=1}^N \omega_i \left( y_i - \hat{m}_i \right)^2$$

We quantify probability quality before and after isotonic calibration using the **Brier Score** and $M$-bin **Expected Calibration Error ($\text{ECE}$)**:

$$\text{Brier} = \frac{1}{N} \sum_{i=1}^N (\hat{p}_i - y_i)^2, \qquad \text{ECE} = \sum_{b=1}^M \frac{\lvert B_b \rvert}{N} \left\lvert \text{acc}(B_b) - \text{conf}(B_b) \right\rvert$$

### Worked Numerical Example (`3x3` Histogram Split Gain & PAVA Merging)
1. **Split Gain Evaluation ($\lambda = 1.0, \gamma = 0.2$):** Suppose parent node totals are $G = -12.0, H = 24.0$ split into Left ($G_L = -10.0, H_L = 9.0$) and Right ($G_R = -2.0, H_R = 15.0$):
   - Left score: $\frac{(-10.0)^2}{9.0 + 1.0} = \frac{100}{10} = 10.00$, optimal leaf weight $w_L^* = -\frac{-10.0}{10.0} = +1.00$.
   - Right score: $\frac{(-2.0)^2}{15.0 + 1.0} = \frac{4}{16} = 0.25$, optimal leaf weight $w_R^* = -\frac{-2.0}{16.0} = +0.125$.
   - Parent score: $\frac{(-12.0)^2}{24.0 + 1.0} = \frac{144}{25} = 5.76$, giving net gain $\mathcal{G}_{\text{split}} = \frac{1}{2}(10.00 + 0.25 - 5.76) - 0.20 = 2.045 > 0$.
2. **PAVA Monotonic Pool Merge:** Given 3 ordered score bins with empirical positive rates $[0.20, 0.55, 0.43]$ and equal weights $[100, 100, 100]$, adjacent bins 2 and 3 violate monotonicity ($0.55 > 0.43$) and are pooled into their weighted mean $\frac{100(0.55) + 100(0.43)}{200} = 0.49$, yielding calibrated sequence $[0.20, 0.49, 0.49]$.

## 4. Serverless L4 GPU & `SparkXGBClassifier` Contract Matrix

| Configuration Layer | Required Property / Parameter | Canonical Value | Rationale & Guardrail |
| :--- | :--- | :--- | :--- |
| **Dynamic Allocation** | `spark.dynamicAllocation.enabled` | `"false"` | Mandatory for Spark Barrier Execution Mode so Rabit ring topology remains fixed |
| **Compute & Disk Tier** | `spark.dataproc.executor.compute.tier` | `"premium"` | L4 GPU accelerators on Serverless Spark require Premium executor compute and disk tiers |
| **Accelerator Type** | `spark.dataproc.executor.resource.accelerator.type` | `"l4"` | Attaches 1 NVIDIA L4 GPU (24 GB GDDR6) per executor container |
| **Task GPU Binding** | `spark.task.resource.gpu.amount` | `"1"` | Schedules 1 barrier task per L4 GPU (`spark.executor.resource.gpu.amount="1"`) |
| **XGBoost Device & Histogram** | `device`, `tree_method` | `"cuda"`, `"hist"` | Builds 256-bin `QuantileDMatrix` directly inside L4 GPU memory |
| **Reserved PySpark Parameters** | `objective`, `nthread` | **Omit (Forbidden)** | `SparkXGBClassifier` and `SparkXGBRegressor` manage objective and thread affinity automatically; passing them raises `ValueError` |

### 4.1 Step-by-Step L4 GPU Execution Lifecycle on Managed Service for Apache Spark

1. **Session & Executor Provisioning (`build_spark_properties(cfg, enable_l4_gpu=True)`):**
   - Requests `spark.dataproc.executor.compute.tier="premium"` and `spark.dataproc.executor.disk.tier="premium"` so Serverless Spark provisions L4 GPU-capable executor nodes.
   - Pins `spark.dynamicAllocation.enabled="false"` and sets `spark.executor.resource.gpu.amount="1"` and `spark.task.resource.gpu.amount="1"` so each barrier task receives exclusive ownership of one NVIDIA L4 GPU (`24 GB` VRAM).
2. **Distributed Columnar Transfer & `QuantileDMatrix` Construction:**
   - Spark partitions are coalesced to match `num_workers` (`df.repartition(num_workers)`).
   - Each barrier task streams its local Arrow/columnar partition into GPU memory and builds a 256-bin quantile sketch (`max_bin=256`) using CUDA threads.
3. **Rabit AllReduce Ring Synchronization:**
   - The driver spawns an ephemeral `RabitTracker` socket and passes connection metadata to all `num_workers` barrier tasks via `BarrierTaskContext`.
   - At each tree depth level, workers compute local $(G_{\text{bin}}, H_{\text{bin}})$ gradient histograms on the L4 GPU and run an in-place AllReduce sum across the Rabit ring so every worker evaluates identical global split gains $\mathcal{G}_{\text{split}}$.
4. **Out-of-Fold Probability Calibration (`IsotonicRegression`):**
   - Raw validation probabilities $\hat{p}_{\text{raw}}$ from `SparkXGBClassifier` are passed into `pyspark.ml.regression.IsotonicRegression(isotonic=True)` to learn a piecewise-constant monotonic calibration mapping that reduces Brier Score and Expected Calibration Error ($\text{ECE}$) without degrading rank order ($\text{AUC-ROC}$).

## 5. Stage 5 — 💥 Break-It at Scale: Dynamic Allocation Barrier Deadlock & Reserved Parameter Guardrail

In **Stage 5**, we demonstrate two classic distributed GPU XGBoost failures and verify our fail-fast guardrails:

| Failure Mode | Trigger Condition | Root Cause in Spark / XGBoost | Fail-Fast Mitigation in `spark_ml_lab` |
| :--- | :--- | :--- | :--- |
| **Barrier Stage Gang-Scheduling Deadlock** | `enable_l4_gpu=True` combined with `spark.dynamicAllocation.enabled="true"` | Spark's `BarrierTaskSetManager` requires all `num_workers` GPU tasks to start simultaneously; dynamic allocation scales executors mid-stage or starves gang reservation | `build_spark_properties()` raises `ValueError` immediately if `extra_spark_conf` attempts to re-enable dynamic allocation on an L4 GPU session |
| **PySpark `SparkXGB` Reserved C-API Conflict** | Passing `objective="binary:logistic"` or `nthread=4` to `SparkXGBClassifier` / `SparkXGBRegressor` | PySpark's `xgboost.spark` wrapper derives the objective automatically from estimator type and binds thread count to `spark.task.cpus` | Omit `objective` and `nthread` from constructor kwargs; validate candidate kwargs with `validate_spark_xgb_kwargs()` prior to barrier submission |
| **VRAM Fragmentation / Partition Skew** | `df.rdd.getNumPartitions() >> num_workers` or uncoalesced small files | Multiple barrier partitions queue sequentially or allocate duplicate `QuantileDMatrix` buffers on the same L4 GPU | Coalesce or repartition training DataFrame to exactly `num_workers` partitions (`repartition_coalesce_plan`) before `.fit()` |

## 6. Complete Official Apache Spark 4.x `pyspark.ml.evaluation` Documentation Index (`7` URLs)

- [`Evaluator` — Abstract Base Class for All Spark ML Evaluators](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.Evaluator.html)
- [`BinaryClassificationEvaluator` — `areaUnderROC` and `areaUnderPR` Binary Classifier Evaluator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.BinaryClassificationEvaluator.html)
- [`MulticlassClassificationEvaluator` — `f1`, `accuracy`, `weightedPrecision`, `weightedRecall`, `logLoss` & `hammingLoss` Evaluator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.MulticlassClassificationEvaluator.html)
- [`MultilabelClassificationEvaluator` — Subset Accuracy, Micro/Macro F1 & Hamming Loss for Multi-Label Sets](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.MultilabelClassificationEvaluator.html)
- [`RegressionEvaluator` — `rmse`, `mse`, `r2`, `mae` & `var` Continuous Regression Evaluator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.RegressionEvaluator.html)
- [`ClusteringEvaluator` — Squared Euclidean & Cosine Silhouette Coefficient Evaluator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.ClusteringEvaluator.html)
- [`RankingEvaluator` — `meanAveragePrecision`, `ndcgAtK`, `precisionAtK` & `recallAtK` Ranking Evaluator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.evaluation.RankingEvaluator.html)

### 6.1 Choosing the Right `pyspark.ml.evaluation` Evaluator for Production Gates

| Evaluator Class | Primary `metricName` Options | Required Input Column Types | Production Model Gate Guidance |
| :--- | :--- | :--- | :--- |
| **`BinaryClassificationEvaluator`** | `"areaUnderPR"`, `"areaUnderROC"` | `rawPredictionCol` (`Vector` or `double`), `labelCol` (`double`) | Prefer `"areaUnderPR"` when positive class prevalence is $< 15$% (e.g., high-tip or fraud propensity) |
| **`MulticlassClassificationEvaluator`** | `"f1"`, `"weightedPrecision"`, `"weightedRecall"`, `"accuracy"`, `"logLoss"` | `predictionCol` (`double`), `probabilityCol` (`Vector` for `logLoss`) | Pair `"logLoss"` with `IsotonicRegression` calibration to verify probability fidelity across classes |
| **`MultilabelClassificationEvaluator`** | `"f1Measure"`, `"accuracy"`, `"precision"`, `"recall"`, `"hammingLoss"` | `predictionCol` (`array<double>`), `labelCol` (`array<double>`) | Use `"hammingLoss"` and micro-averaged `"f1Measure"` for multi-tag trip anomaly classification |
| **`RegressionEvaluator`** | `"rmse"`, `"mae"`, `"r2"`, `"mse"`, `"var"` | `predictionCol` (`double`), `labelCol` (`double`) | Pair `"rmse"` (penalizes tail errors) with `"mae"` (robust to extreme fare outliers) |
| **`ClusteringEvaluator`** | `"silhouette"` (`distanceMeasure="squaredEuclidean"` or `"cosine"`) | `predictionCol` (`double`), `featuresCol` (`Vector`) | Use `"cosine"` distance for L2-normalized TF-IDF or embedding vectors |
| **`RankingEvaluator`** | `"ndcgAtK"`, `"meanAveragePrecision"`, `"precisionAtK"`, `"recallAtK"` | `predictionCol` (`array<double>`), `labelCol` (`array<double>`) | Use `"ndcgAtK"` ($k=10$) to reward placing high-affinity destination zones at the top of recommendation lists |

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`04.2_gpu_xgboost_on_managed_spark_l4.ipynb`](04.2_gpu_xgboost_on_managed_spark_l4.ipynb) | 5-badge, 8-stage interactive cloud notebook covering L4 GPU `SparkXGBClassifier`, `SparkXGBRegressor`, `IsotonicRegression` calibration, and all 7 evaluators | Open in Colab / Colab Enterprise / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script configuring Serverless L4 GPU `SparkXGBClassifier`, `SparkXGBRegressor`, and PAVA `IsotonicRegression` calibration | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for L4 GPU `SparkXGBClassifier` configuration and PAVA calibration | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/solution.py --dry-run` |

## 8. Key Engineering Takeaways

1. **Always Disable Dynamic Allocation for GPU Barrier Stages:** Spark's barrier scheduler (`BarrierTaskContext`) requires a fixed executor topology for the lifetime of the Rabit AllReduce ring; `build_spark_properties(cfg, enable_l4_gpu=True)` enforces `spark.dynamicAllocation.enabled="false"` automatically.
2. **Never Pass `objective` or `nthread` to `SparkXGBClassifier` / `SparkXGBRegressor`:** The PySpark wrapper manages objective selection and task thread binding internally; overriding them raises an immediate `ValueError`.
3. **Calibrate Boosted-Tree Probabilities Before Downstream Decision Thresholding:** Applying distributed `IsotonicRegression` (PAVA) on a held-out calibration split repairs the sigmoidal distortion typical of boosted decision trees, lowering Brier Score and $\text{ECE}$ while preserving monotonic ranking.

## 9. FinOps & L4 GPU Resource Teardown Checklist

| Stage | Verification Action | Expected Result |
| :--- | :--- | :--- |
| **Pre-Flight Quota & Region Check** | `verify_gcp_preflight(cfg)` | Confirms active ADC, target region (`us-central1`), and GCS staging bucket reachability |
| **GPU Executor Property Audit** | `build_spark_properties(cfg, enable_l4_gpu=True)` | Asserts `dataproc.tier=premium`, `accelerator.type=l4`, `gpu.amount=1`, and `dynamicAllocation.enabled=false` |
| **Pre-Fit Partition Alignment** | `repartition_coalesce_plan(current_partitions, num_workers)` | Aligns DataFrame partition count to `num_workers` so every L4 GPU task processes one balanced `QuantileDMatrix` shard |
| **Calibration Quality Gate** | Compare `brier_raw` vs. `brier_cal` and `ece_raw` vs. `ece_cal` | Asserts `brier_cal <= brier_raw` and `ece_cal <= ece_raw` on held-out calibration records |
| **Mandatory Session & Artifact Cleanup** | `teardown_owner("04_2_gpu_xgboost_l4")` + `list_resources(owner=...)` | Terminates registered L4 GPU sessions/batches and confirms `len(list_resources(owner=...)) == 0` |


