# 🧠 Module 04 — Distributed Classical ML, L4 GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration

> **Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering Workshop**
> **Cloud Runtimes:** Managed Service for Apache Spark Serverless Runtime `3.0` (`Apache Spark 4.1.2`), Serverless NVIDIA L4 GPU Executors (`spark.dataproc.executor.resource.accelerator.type=l4`, `spark.dynamicAllocation.enabled=false`), and Serverless Batch (`submit_serverless_batch`)
> **Companion Reference Hubs:** [`../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [`../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) · [`../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md) · [`../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md) · [`../cheatsheets/06_mllib_to_spark4_migration.md`](../cheatsheets/06_mllib_to_spark4_migration.md) · [`../slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md`](../slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md)

## 1. Module Overview & Architectural Philosophy

Once high-volume lakehouse tables are curated in BigLake Iceberg and accelerated via Catalyst and Lightning Engine, production AI teams must train, calibrate, tune, and migrate distributed machine learning estimators across billions of feature rows without driver OOM bottlenecks or silent NaN metric corruption. **Module 04** covers four core distributed ML execution paradigms on Google Cloud Managed Service for Apache Spark:

1. **Distributed OWL-QN / IRLS Linear Models, PLANET Tree Ensembles & Survival Analysis (Lesson `04.1`):** Train L1/L2 ElasticNet `LogisticRegression` and `LinearRegression` via distributed L-BFGS / OWL-QN `treeAggregate` reductions, model skewed financial severity with `GeneralizedLinearRegression` (`Gamma`, `Poisson`, `Tweedie` IRLS), predict right-censored duration quantiles with `AFTSurvivalRegression` (Weibull Accelerated Failure Time), and scale histogram-binned decision trees (`DecisionTreeClassifier`, `RandomForestClassifier`, `GBTClassifier`, `FMClassifier`, `LinearSVC`, `MultilayerPerceptronClassifier`, `NaiveBayes`, `OneVsRest`, and `IsotonicRegression`).
2. **Barrier Gang-Scheduled L4 GPU XGBoost & Isotonic Calibration (Lesson `04.2`):** Provision NVIDIA L4 GPUs on Managed Spark Serverless (`spark.dataproc.executor.compute.tier=premium`, `spark.dataproc.executor.resource.accelerator.type=l4`, `spark.dynamicAllocation.enabled=false`), train distributed `SparkXGBClassifier` and `SparkXGBRegressor` (`tree_method="hist"`, `device="cuda"`) via the Rabit AllReduce ring communicator, calibrate predicted probabilities with Pool-Adjacent-Violators (`IsotonicRegression`), and evaluate across all seven `pyspark.ml.evaluation` contracts.
3. **Blocked ALS Collaborative Filtering, Unsupervised Clustering, Frequent Pattern Mining & Parallel Tuning (Lesson `04.3`):** Factorize sparse user-item interaction graphs via in-block/out-block `ALS` (`coldStartStrategy="drop"`, `implicitPrefs=True`), evaluate top-$K$ rankings with `RankingEvaluator` (`ndcgAtK`, `precisionAtK`, `meanAveragePrecision`), segment riders with `KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, and `PowerIterationClustering`, mine basket association rules with `FPGrowth` and `PrefixSpan`, and bound hyperparameter search memory via `CrossValidator(parallelism=4, collectSubModels=False)`.
4. **Legacy `pyspark.mllib` RDD to Spark 4.x `pyspark.ml` DataFrame Migration (Lesson `04.4`):** Execute legacy `pyspark.mllib` RDD workloads (`LabeledPoint`, `mllib.linalg.Vectors`) inside non-Connect Serverless Spark Batches (`submit_serverless_batch`), translate them into Catalyst-optimized `pyspark.ml` DataFrame pipelines on `ManagedSparkSession` (`Spark Connect`), and prove numerical weight and probability parity via `numpy.allclose`.

## 2. End-to-End Distributed ML & GPU Execution Topology

```mermaid
flowchart TB
    subgraph L041["Lesson 04.1 — OWL-QN Linear, GLM IRLS, PLANET Trees & Weibull AFT Survival"]
        GLM["LogisticRegression & GeneralizedLinearRegression<br/>(OWL-QN / L-BFGS / Weighted Least Squares IRLS)"]
        Trees["RandomForest & GBT Ensembles<br/>(PLANET Yggdrasil Quantile Histograms)"]
        AFT["AFTSurvivalRegression<br/>(Right-Censored Weibull Log-Linear Quantiles)"]
        GLM --> Trees --> AFT
    end

    subgraph L042["Lesson 04.2 — Serverless L4 GPU SparkXGB & Isotonic Calibration"]
        Barrier["Barrier Execution Mode (Stage-Level Gang Scheduling)<br/>spark.dynamicAllocation.enabled=false + L4 GPU"]
        Rabit["SparkXGBClassifier / SparkXGBRegressor<br/>(tree_method='hist', device='cuda', Rabit AllReduce)"]
        IsoCal["IsotonicRegression PAVA Calibration<br/>& pyspark.ml.evaluation Suite"]
        Barrier --> Rabit --> IsoCal
    end

    subgraph L043["Lesson 04.3 — Blocked ALS, Clustering, FPM & Parallel CrossValidator"]
        ALSBlock["Blocked ALS Matrix Factorization<br/>(numUserBlocks / numItemBlocks, coldStartStrategy='drop')"]
        ClusterFPM["KMeans / BisectingKMeans / GMM / LDA<br/>+ FPGrowth & PrefixSpan Pattern Mining"]
        Tuning["CrossValidator & TrainValidationSplit<br/>(parallelism=4, collectSubModels=False)"]
        ALSBlock --> ClusterFPM --> Tuning
    end

    subgraph L044["Lesson 04.4 — Legacy pyspark.mllib RDD Batch to pyspark.ml Connect Parity"]
        BatchRDD["Serverless Batch (submit_serverless_batch)<br/>Legacy pyspark.mllib RDD LabeledPoint Baseline"]
        ConnectML["ManagedSparkSession (Spark Connect 4.x)<br/>Catalyst pyspark.ml DataFrame Pipeline"]
        Parity["Numerical Parity Gate<br/>np.allclose(w_mllib, w_ml, rtol=1e-4, atol=1e-4)"]
        BatchRDD --> ConnectML --> Parity
    end

    L041 --> L042 --> L043 --> L044
```

## 3. Lesson Curriculum & Navigation Matrix

Each lesson in Module 04 includes a `>= 175`-line engineering lecture `README.md`, a 5-badge 8-stage interactive `.ipynb` notebook with sanitized outputs and a **Stage 5 — 💥 Break-It at Scale** forensic diagnostic, plus standalone `demo.py`, `exercise.py`, and `solution.py` scripts:

| Lesson | Title & Directory | Core Google Cloud & Apache Spark 4.x Capabilities | Primary Artifacts |
| :--- | :--- | :--- | :--- |
| **04.1** | [Distributed GLM, Tree Ensembles & Survival Analysis](./04.1_distributed_glm_tree_ensembles_and_survival/README.md) | `LogisticRegression`, `GeneralizedLinearRegression` (`Gamma`/`Poisson`/`Tweedie`), `AFTSurvivalRegression`, `DecisionTreeClassifier`, `RandomForestClassifier`, `GBTClassifier`, `FMClassifier`, `LinearSVC`, `MultilayerPerceptronClassifier`, `NaiveBayes`, `OneVsRest`, `IsotonicRegression` (`53` Spark ML URLs) | [README.md](./04.1_distributed_glm_tree_ensembles_and_survival/README.md) · [Notebook](./04.1_distributed_glm_tree_ensembles_and_survival/04.1_distributed_glm_tree_ensembles_and_survival.ipynb) · [`demo.py`](./04.1_distributed_glm_tree_ensembles_and_survival/demo.py) · [`exercise.py`](./04.1_distributed_glm_tree_ensembles_and_survival/exercise.py) · [`solution.py`](./04.1_distributed_glm_tree_ensembles_and_survival/solution.py) |
| **04.2** | [GPU-Accelerated XGBoost on Managed Spark L4 GPUs](./04.2_gpu_xgboost_on_managed_spark_l4/README.md) | Serverless NVIDIA L4 GPU (`enable_l4_gpu=True`, `spark.dynamicAllocation.enabled=false`), `SparkXGBClassifier` & `SparkXGBRegressor` (`tree_method="hist"`, `device="cuda"`), PAVA `IsotonicRegression` calibration, and all `7` `pyspark.ml.evaluation.*` evaluators | [README.md](./04.2_gpu_xgboost_on_managed_spark_l4/README.md) · [Notebook](./04.2_gpu_xgboost_on_managed_spark_l4/04.2_gpu_xgboost_on_managed_spark_l4.ipynb) · [`demo.py`](./04.2_gpu_xgboost_on_managed_spark_l4/demo.py) · [`exercise.py`](./04.2_gpu_xgboost_on_managed_spark_l4/exercise.py) · [`solution.py`](./04.2_gpu_xgboost_on_managed_spark_l4/solution.py) |
| **04.3** | [Blocked ALS Recommendations, Clustering, FPM & Tuning](./04.3_als_recommendations_clustering_fpm_and_tuning/README.md) | Blocked `ALS(coldStartStrategy="drop")`, `RankingEvaluator`, `KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, `PowerIterationClustering`, `FPGrowth`, `PrefixSpan`, `CrossValidator(parallelism=4)`, `TrainValidationSplit`, `ParamGridBuilder` (`28` Spark ML URLs) | [README.md](./04.3_als_recommendations_clustering_fpm_and_tuning/README.md) · [Notebook](./04.3_als_recommendations_clustering_fpm_and_tuning/04.3_als_recommendations_clustering_fpm_and_tuning.ipynb) · [`demo.py`](./04.3_als_recommendations_clustering_fpm_and_tuning/demo.py) · [`exercise.py`](./04.3_als_recommendations_clustering_fpm_and_tuning/exercise.py) · [`solution.py`](./04.3_als_recommendations_clustering_fpm_and_tuning/solution.py) |
| **04.4** | [Legacy `pyspark.mllib` RDD to `pyspark.ml` DataFrame Migration](./04.4_mllib_rdd_to_dataframe_ml_migration/README.md) | Non-Connect Serverless Batch (`submit_serverless_batch`) legacy `pyspark.mllib` RDD extraction, `ManagedSparkSession` `pyspark.ml` DataFrame pipeline translation, `mllib_to_ml_vector` bridge, and `np.allclose` numerical parity verification | [README.md](./04.4_mllib_rdd_to_dataframe_ml_migration/README.md) · [Notebook](./04.4_mllib_rdd_to_dataframe_ml_migration/04.4_mllib_rdd_to_dataframe_ml_migration.ipynb) · [`demo.py`](./04.4_mllib_rdd_to_dataframe_ml_migration/demo.py) · [`exercise.py`](./04.4_mllib_rdd_to_dataframe_ml_migration/exercise.py) · [`solution.py`](./04.4_mllib_rdd_to_dataframe_ml_migration/solution.py) |

## 4. Production Distributed ML Guardrails & Anti-Pattern Matrix

| Distributed ML Component | Production Contract / Required Configuration | Common Anti-Pattern | Failure Mechanism & Remediation |
| :--- | :--- | :--- | :--- |
| **High-Dimension Linear / GLM (`04.1`)** | Bound feature dimension $d \le 4096$ for IRLS Cholesky or switch solver to `l-bfgs` / `owl-qn` | Running normal-equation Cholesky IRLS on $d > 10{,}000$ sparse OHE features | Driver OOM collecting the $O(d^2)$ normal matrix; use `LogisticRegression` / `LinearRegression(solver="l-bfgs")` or `FeatureHasher` |
| **Weibull AFT Survival (`04.1`)** | Strictly positive duration targets $T_i > 0$ and binary censor indicator $c_i \in \lbrace 0.0, 1.0 \rbrace$ | Passing $T_i \le 0$ (`0.0` durations) to `AFTSurvivalRegression` | $\ln(T_i)$ diverges to $-\infty$; filter or floor sub-second durations to $\epsilon = 10^{-3}$ prior to fitting |
| **Serverless L4 GPU `SparkXGB` (`04.2`)** | `enable_l4_gpu=True`, `spark.dynamicAllocation.enabled="false"`, `device="cuda"`, `tree_method="hist"` | Leaving `spark.dynamicAllocation.enabled="true"` or passing forbidden `objective=` / `nthread=` kwargs | Barrier gang scheduler aborts when dynamic allocation scales executors mid-epoch; `SparkXGBClassifier` derives objective and thread bindings automatically |
| **Blocked `ALS` Collaborative Filtering (`04.3`)** | Explicit `coldStartStrategy="drop"`, `checkpointInterval=5`, `numUserBlocks=16`, `numItemBlocks=16` | Default `coldStartStrategy="nan"` with `RegressionEvaluator` / `RankingEvaluator` | Cold-start test users/items emit `NaN` predictions that poison the entire fold evaluation metric to `NaN` |
| **`CrossValidator` Grid Search (`04.3`)** | `parallelism=4`, `collectSubModels=False` | `collectSubModels=True` over a $5 \times 36$ tree grid | Retains $180$ full ensemble model copies on the remote session/driver heap |
| **`pyspark.mllib` RDD Migration (`04.4`)** | Run legacy `pyspark.mllib` inside `submit_serverless_batch`; run `pyspark.ml` on `ManagedSparkSession` (`Spark Connect`) | Invoking `spark.sparkContext` on a `ManagedSparkSession` Spark Connect session | Spark Connect gRPC clients have no `SparkContext` (`PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED]`) |

## 5. Module Verification Commands

```bash
# Run offline dry-run verification across all 4 Module 04 lessons
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/demo.py --dry-run
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/demo.py --dry-run
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/demo.py --dry-run
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/demo.py --dry-run

# Validate notebooks, Markdown, links, retired models, and Ruff lint across Module 04
python3 tools/check_notebooks.py --require-executed workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als
python3 tools/check_markdown.py workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als
python3 tools/check_links.py workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als
python3 tools/check_retired_models.py workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als
workshops/apache-spark-ml/.venv/bin/ruff check workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als
```

## 6. Companion Reference Hub Resources

- **Textbook Lecture Chapter:** [`../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md)
- **Visual Architecture Blueprint:** [`../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md)
- **PySpark ML Connect Pipeline & Tuning Cheatsheet:** [`../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)
- **GPU XGBoost, TorchDistributor & DeepSpeed Cheatsheet:** [`../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
- **`pyspark.mllib` to Spark 4.x `pyspark.ml` Migration Cheatsheet:** [`../cheatsheets/06_mllib_to_spark4_migration.md`](../cheatsheets/06_mllib_to_spark4_migration.md)
- **Marp Slide Deck:** [`../slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md`](../slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md)
- **Saved Calibration Diagnostic Figure:** [`../assets/04_distributed_gpu_xgboost_calibration_curve.png`](../assets/04_distributed_gpu_xgboost_calibration_curve.png)
