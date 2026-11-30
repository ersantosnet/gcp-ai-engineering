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

## 🧠 Intuition First

### GPU Gradient & Hessian Histograms Over Rabit AllReduce (`SparkXGB`)
- **What it does:** Compresses each L4 GPU partition into `256` quantile bins (`approxQuantile` / `QuantileDMatrix`), sums first-order gradients ($G$) and second-order Hessian curvatures ($H$) per bin, and runs a Rabit Ring-AllReduce sum across barrier workers (the histogram counterpart of `TorchDistributor` gradient averaging) before taking damped Newton leaf steps.
- **Why you care:** AllReduce traffic scales with `features * 256` bins rather than row count $N$, letting gang-scheduled L4 GPUs score splits over millions of trips in milliseconds—provided dynamic allocation stays disabled so the barrier ring never deadlocks.
- **Knob to turn:** `max_depth`, `learning_rate`, `reg_lambda` ($\lambda$, L2 leaf damping), `gamma` ($\gamma$, minimum split gain), and `scale_pos_weight` ($w_+$ for rare positives). **Misleading defaults & traps:** Setting `scale_pos_weight > 1` shifts raw log-odds by $+\ln w_+$, which keeps rank order (`AUC-ROC`) intact while skewing raw probabilities upward; passing `objective` or `nthread` to `SparkXGBClassifier` / `SparkXGBRegressor` raises `ValueError`; and leaving `spark.dynamicAllocation.enabled=true` deadlocks `BarrierTaskSetManager`.
- **Formula:**
  $$w_j^* = -\frac{G_j}{H_j + \lambda}, \qquad \mathcal{G}_{\text{split}} = \frac{1}{2}\left(\frac{G_L^2}{H_L + \lambda} + \frac{G_R^2}{H_R + \lambda} - \frac{(G_L + G_R)^2}{H_L + H_R + \lambda}\right) - \gamma$$
- **Python intuition:**
  ```python
  w_left, w_right = -g_l / (h_l + reg_lambda), -g_r / (h_r + reg_lambda)
  leaf_score = lambda g, h: (g * g) / (h + reg_lambda)
  split_gain = 0.5 * (leaf_score(g_l, h_l) + leaf_score(g_r, h_r) - leaf_score(g_l + g_r, h_l + h_r)) - gamma
  ```
- **Worked example:** At $\lambda = 1.0$ and $\gamma = 0.2$, splitting parent $(G, H) = (-12.0, 24.0)$ into Left $(-10.0, 9.0)$ and Right $(-2.0, 15.0)$ produces positive net gain `2.045 > 0` in the table below:

| Node | Gradient Sum `G` | Hessian Sum `H` | Damped Leaf Weight `-G / (H + 1)` | Node Score `G^2 / (H + 1)` |
| :--- | :---: | :---: | :---: | :---: |
| **Parent (`I_L U I_R`)** | `-12.0` | `24.0` | `+0.480` | `5.76` |
| **Left Child (`I_L`)** | `-10.0` | `9.0` | `+1.000` | `10.00` |
| **Right Child (`I_R`)** | `-2.0` | `15.0` | `+0.125` | `0.25` |

- **Go deeper:** [Calculus for learning (`00/02`)](../../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Distributed aggregation and Ring-AllReduce (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Trees, forests, and boosting (`02/03`)](../../../../learning/02-supervised-learning/03_trees_forests_and_boosting.ipynb)

### Isotonic Probability Calibration (PAVA) vs. Platt Sigmoid Calibration
- **What it does:** Fits a non-decreasing step mapping (`IsotonicRegression`, Pool-Adjacent-Violators / PAVA) on held-out raw tree probabilities by averaging adjacent bins whenever empirical positive rates drop out of order.
- **Why you care:** Boosted trees distort probabilities near `0` and `1` (and shift log-odds under `scale_pos_weight`), so calibrating on a disjoint split reduces Brier Score and Expected Calibration Error (`ECE`) before cost-based decision thresholds run, without altering monotonic ranking.
- **Knob to turn:** `IsotonicRegression(isotonic=True)` fit strictly on a held-out calibration split (never on training rows). **Small-sample overfitting trap (`~1,000` rows):** Because PAVA fits a free-form non-parametric step function, **`IsotonicRegression` overfits below `~1,000` calibration rows** by memorizing noisy empirical jumps—on smaller calibration sets (`< ~1,000` rows), prefer parametric **Platt / sigmoid calibration** (fitting a 2-parameter `LogisticRegression` on raw log-odds margins).
- **Python intuition:**
  ```python
  calibrator_kind = "isotonic_pava" if len(y_cal) >= 1_000 else "platt_sigmoid"
  brier = float(np.mean((probs - y_cal) ** 2))
  ece = sum((len(b) / len(y_cal)) * abs(float(y_cal[b].mean() - probs[b].mean())) for b in prob_bins)
  pooled_rate = (100 * 0.55 + 100 * 0.43) / 200.0  # PAVA merge on [0.20, 0.55, 0.43] -> [0.20, 0.49, 0.49]
  ```
- **Worked example:** Across three ordered score bins with empirical positive rates `[0.20, 0.55, 0.43]` and equal weights `[100, 100, 100]`, bins 2 and 3 violate monotonicity (`0.55 > 0.43`) and merge into `(55 + 43) / 200 = 0.49`, producing calibrated probabilities **`[0.20, 0.49, 0.49]`** (while net tree split gain above evaluates to `0.5 * (10.00 + 0.25 - 5.76) - 0.20 = 2.045`).
- **Go deeper:** [Probability and log-odds (`00/03`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Metrics, thresholds, and calibration (`02/04`)](../../../../learning/02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb)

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

## 6. Complete Official Apache Spark 4.x `pyspark.ml.evaluation` Documentation Index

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
3. **Calibrate Boosted-Tree Probabilities (`>= ~1,000` Rows for PAVA, Sigmoid Below That):** Applying distributed `IsotonicRegression` (PAVA) on a held-out calibration split repairs boosted-tree probability distortion (lowering Brier Score and `ECE` while preserving rank order), whereas calibration splits below **`~1,000` rows** should use parametric Platt/sigmoid calibration to avoid step-function overfitting.

## 9. FinOps & L4 GPU Resource Teardown Checklist

| Stage | Verification Action | Expected Result |
| :--- | :--- | :--- |
| **Pre-Flight Quota & Region Check** | `verify_gcp_preflight(cfg)` | Confirms active ADC, target region (`us-central1`), and GCS staging bucket reachability |
| **GPU Executor Property Audit** | `build_spark_properties(cfg, enable_l4_gpu=True)` | Asserts `dataproc.tier=premium`, `accelerator.type=l4`, `gpu.amount=1`, and `dynamicAllocation.enabled=false` |
| **Pre-Fit Partition Alignment** | `repartition_coalesce_plan(current_partitions, num_workers)` | Aligns DataFrame partition count to `num_workers` so every L4 GPU task processes one balanced `QuantileDMatrix` shard |
| **Calibration Quality Gate** | Compare `brier_raw` vs. `brier_cal` and `ece_raw` vs. `ece_cal` | Asserts `brier_cal <= brier_raw` and `ece_cal <= ece_raw` on held-out calibration records |
| **Mandatory Session & Artifact Cleanup** | `teardown_owner("04_2_gpu_xgboost_l4")` + `list_resources(owner=...)` | Terminates registered L4 GPU sessions/batches and confirms `len(list_resources(owner=...)) == 0` |


