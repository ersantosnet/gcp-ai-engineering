# Architecture Blueprint 04: Distributed GPU XGBoost (`SparkXGBClassifier` Rabit/NCCL Ring) and Blocked ALS Matrix Factorization Topology

> **Scope:** Module 04 (`` `04_distributed_ml_xgboost_and_als` ``) — Distributed IRLS/Tree/Survival Solvers, Dataproc Serverless L4 GPU `SparkXGBClassifier` Gang-Scheduled Rabit/NCCL Ring (`spark.dynamicAllocation.enabled=false`), Blocked Alternating Least Squares (ALS) In-Link/Out-Link Shuffle Graph, and Serverless Batch `pyspark.mllib` Migration
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md` `` | [Cheatsheet 04](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)

## 1. Architectural Context: Why Gang-Scheduled GPU Rings Differ from Elastic MapReduce

Standard Apache Spark stages follow an **elastic, task-independent MapReduce execution model**: if a stage has 200 tasks and only 4 executors are currently running, Spark schedules 4 waves of tasks sequentially; if dynamic allocation adds or preempts an executor mid-stage, only the lost task is recomputed.

Distributed gradient boosted decision trees on GPUs (`xgboost.spark.SparkXGBClassifier` and `SparkXGBRegressor` with `device="cuda"` / `use_gpu=True`) violate the task-independent assumption. During tree construction, all $W$ workers must hold their quantile histogram shards in GPU VRAM simultaneously and execute synchronous **Rabit (`AllReduce`) / NCCL ring-allreduce** collectives across all $W$ GPUs at every tree depth level:
1. **The Dynamic Allocation Deadlock:** If `spark.dynamicAllocation.enabled=true` scales down an idle executor or scales up asynchronously while Rabit/NCCL is waiting for `num_workers=W` peers to join the barrier ring, the communicator deadlocks or aborts the entire job.
2. **Mandatory Static Gang Allocation:** Every distributed GPU XGBoost workload on Google Cloud Managed Spark MUST enforce `spark.dynamicAllocation.enabled=false`, explicit `spark.executor.instances=W`, and fractional/exclusive GPU task scheduling (`spark.executor.resource.gpu.amount=1`, `spark.task.resource.gpu.amount=1.0`).

## 2. Serverless L4 GPU `SparkXGBClassifier` Rabit/NCCL Execution Topology

```mermaid
sequenceDiagram
    autonumber
    participant Client as "Spark Connect Client / Batch Driver<br/>(SparkXGBClassifier)"
    participant Tracker as "Rabit Tracker on Spark Driver<br/>(Host/Port Coordination Server)"
    participant Barrier as "Spark Barrier Task Scheduler<br/>(spark.dynamicAllocation.enabled=false)"
    participant GPU0 as "Executor 0 (NVIDIA L4 GPU 24GB)<br/>DeviceQuantileDMatrix Shard 0"
    participant GPU1 as "Executor 1 (NVIDIA L4 GPU 24GB)<br/>DeviceQuantileDMatrix Shard 1"

    Client->>Tracker: "1. Start Rabit Tracker on Driver (num_workers=2)"
    Client->>Barrier: "2. Launch barrier stage (2 tasks, 1.0 GPU/task, dynamicAllocation=false)"
    Barrier->>GPU0: "Assign Task 0 + CUDA_VISIBLE_DEVICES=0 + Rabit Tracker URI"
    Barrier->>GPU1: "Assign Task 1 + CUDA_VISIBLE_DEVICES=0 + Rabit Tracker URI"
    GPU0->>Tracker: "Register Worker Rank 0 & exchange peer socket endpoints"
    GPU1->>Tracker: "Register Worker Rank 1 & exchange peer socket endpoints"
    GPU0->>GPU0: "3. Stream Arrow batches -> GPU VRAM DeviceQuantileDMatrix (256 bins)"
    GPU1->>GPU1: "3. Stream Arrow batches -> GPU VRAM DeviceQuantileDMatrix (256 bins)"
    loop "For each boosting round m = 1..M and tree depth d = 1..D"
        GPU0->>GPU0: "Compute local gradient G_L, H_L histogram on CUDA cores"
        GPU1->>GPU1: "Compute local gradient G_R, H_R histogram on CUDA cores"
        GPU0->>GPU1: "4. NCCL / Rabit AllReduce(G_hist, H_hist) across internal VPC subnet"
        GPU1->>GPU0: "4. NCCL / Rabit AllReduce(G_hist, H_hist) across internal VPC subnet"
        GPU0->>GPU0: "Evaluate exact global split gain G_split & update tree node"
        GPU1->>GPU1: "Evaluate exact global split gain G_split & update tree node"
    end
    GPU0-->>Client: "5. Return serialized Booster raw bytes to Driver -> SparkXGBClassifierModel"
```

### Mandatory `SparkXGBClassifier` API & Parameter Guardrails
1. **Never Pass `objective=` Explicitly to `SparkXGBClassifier`:**
   - `SparkXGBClassifier` automatically sets `binary:logistic` (for binary labels) or `multi:softprob` (for multiclass labels) based on label cardinality. Passing `objective="binary:logistic"` to `SparkXGBClassifier.__init__()` raises `ValueError: Please do not set objective for SparkXGBClassifier`.
2. **Stage-Level Resource Profile & DWS Flex Start:**
   - When submitting a Serverless L4 GPU batch via `spark_ml_lab.batches.submit_serverless_batch(..., enable_l4_gpu=True)`, configure `spark.dataproc.executor.compute.tier="premium"`, `spark.dataproc.executor.resource.accelerator.type="l4"`, `spark.dynamicAllocation.enabled="false"`, and Dynamic Workload Scheduler `allocationTimeout="1800s"`.

## 3. Blocked Alternating Least Squares (ALS) In-Link / Out-Link Shuffle Topology

When factorizing a sparse user-item interaction matrix $R \in \mathbb{R}^{\lvert U \rvert \times \lvert I \rvert}$ into low-rank latent factors $U \in \mathbb{R}^{\lvert U \rvert \times k}$ and $V \in \mathbb{R}^{\lvert I \rvert \times k}$ ($k \ll \min(\lvert U \rvert, \lvert I \rvert)$), naive pairwise joins shuffle every user factor vector $u_i$ once for every item rated by user $i$, causing $O(\text{nnz}(R) \cdot k)$ network amplification.

Spark's `pyspark.ml.recommendation.ALS` avoids this via a **Blocked Bipartite Graph Topology**:

```mermaid
flowchart LR
    subgraph Partitioning["1. Deterministic Hash Blocking"]
        UBlock["User Blocks U_1 .. U_B<br/>(numUserBlocks = 10)"]
        IBlock["Item Blocks I_1 .. I_B<br/>(numItemBlocks = 10)"]
    end

    subgraph LinkGraph["2. Cached InBlock & OutBlock Adjacency"]
        OutU["User Out-Links<br/>(Which Item Blocks need u_i?)"]
        InI["Item In-Links<br/>(Ratings grouped by source User Block)"]
        UBlock --> OutU
        IBlock --> InI
    end

    subgraph AlternatingStep["3. Alternating Ridge Solve (Cholesky k x k)"]
        SendU["Send each u_i at most ONCE<br/>per destination Item Block"]
        SolveI["Solve Normal Equations for v_j:<br/>(U_Omega^T U_Omega + lambda I_k) v_j = U_Omega^T r_j"]
        Ckpt["Periodic Lineage Truncation<br/>(checkpointInterval = 10)"]
        OutU --> SendU --> SolveI --> Ckpt
    end
```

### Critical ALS Production Guardrails
- **`coldStartStrategy="drop"`:** During `CrossValidator` k-fold splitting or temporal holdout evaluation, users or items appearing *only* in the validation fold produce `NaN` predictions (`u_i \cdot v_j = \text{NaN}`). If `coldStartStrategy="nan"` (the Spark default), a single cold-start row causes `RegressionEvaluator(metricName="rmse")` to return `NaN` for the entire hyperparameter grid! Always set `coldStartStrategy="drop"` on `ALS` during evaluation.
- **Lineage Checkpointing (`checkpointInterval=10`):** Because ALS alternates between user and item normal-equation shuffles across `maxIter=10..20` iterations, the Catalyst RDD lineage graph grows exponentially without checkpointing (`StackOverflowError` in the driver DAGScheduler). Set `spark.sparkContext.setCheckpointDir("gs://my-project-id-spark-staging/checkpoints")` when `maxIter >= 15`.

## 4. Classical & GPU Distributed Estimator Decision Matrix

| Estimator / Algorithm | Communication Pattern | Memory Bottleneck | Key Stability / Scaling Parameters | Best Runtime Tier |
| :--- | :--- | :--- | :--- | :--- |
| **`GeneralizedLinearRegression` (IRLS)** | MapReduce `treeAggregate` of $d \times d$ weighted Gram matrix $X^{\top}WX$ per iteration | Driver Cholesky solve requires $O(d^2)$ RAM (`d <= 4096` features) | `family="tweedie"`, `variancePower=1.5`, `regParam=0.01`, `maxIter=25` | Runtime `3.0` Spark Connect (`ManagedSparkSession`) |
| **`GBTClassifier` (CPU Histogram)** | MapReduce `treeAggregate` of feature bin gradients per depth level | Executor memory for `maxBins` histograms across active leaf splits | `maxDepth=6`, `maxBins=64`, `subsamplingRate=0.8`, `stepSize=0.1` | Runtime `3.0` / `2.3` Lightning Engine |
| **`SparkXGBClassifier` (L4 GPU)** | Synchronous **Rabit / NCCL `AllReduce`** ring across gang-scheduled L4 GPUs | GPU VRAM (`24 GB` per L4) holding `DeviceQuantileDMatrix` | `device="cuda"`, `num_workers=2`, `tree_method="hist"`, `spark.dynamicAllocation.enabled=false` | Dataproc Serverless L4 GPU Batch (`04.2`) |
| **`ALS` (Collaborative Filtering)** | Blocked bipartite in-link/out-link shuffle (`numUserBlocks` $\times$ `numItemBlocks`) | Executor memory caching `InBlock`/`OutBlock` arrays + $k \times k$ Cholesky | `rank=16`, `regParam=0.1`, `implicitPrefs=True`, `coldStartStrategy="drop"` | Runtime `3.0` Spark Connect (`04.3`) |
| **Legacy `pyspark.mllib` RDD Models** | Low-level RDD `treeAggregate` over `LabeledPoint` & `mllib.linalg.Vector` | Driver/Executor Python worker pickling overhead (not supported on Spark Connect) | Migrate to `pyspark.ml` `Pipeline` and verify via `np.allclose(..., rtol=1e-4)` | Serverless Spark Batch -> Spark Connect (`04.4`) |

## 5. Legacy `pyspark.mllib` RDD to Spark 4.x `pyspark.ml` Connect Migration Architecture

Because Spark Connect intentionally omits the low-level RDD `SparkContext` (`spark.sparkContext` raises `PySparkNotImplementedError` on remote gRPC clients), legacy `pyspark.mllib` pipelines must follow a two-stage strangler migration pattern (`Lesson 04.4` and [Cheatsheet 06](../cheatsheets/06_mllib_to_spark4_migration.md)):
1. **Baseline Parity Verification on Serverless Batch:** Execute the legacy `pyspark.mllib` RDD pipeline inside a Dataproc Serverless Batch (where `spark.sparkContext` is available on the cluster driver) and export reference predictions and model coefficients to `gs://my-project-id-lakehouse/migration_audit/`.
2. **Cloud-Native `pyspark.ml` Pipeline on Spark Connect:** Re-implement the workflow using DataFrame-based `pyspark.ml` transformers (`VectorAssembler`, `StandardScaler`, `LogisticRegression` / `RandomForestClassifier` / `KMeans`) over `ManagedSparkSession` (`@try_remote_fit`) and assert mathematical equivalence via `np.allclose(mllib_preds, ml_connect_preds, rtol=1e-4, atol=1e-4)`.

## 6. Reference Code Blueprint & Module 04 Lesson Alignment

```python
from pyspark.ml.recommendation import ALS
from xgboost.spark import SparkXGBClassifier

# 1. Serverless L4 GPU SparkXGBClassifier (NOTE: never pass objective= explicitly!)
xgb_gpu = SparkXGBClassifier(
    features_col="features",
    label_col="is_high_tip",
    num_workers=2,
    device="cuda",
    tree_method="hist",
    max_depth=6,
    learning_rate=0.08,
    n_estimators=120,
    eval_metric="aucpr",
)

# 2. Blocked ALS Collaborative Filtering with coldStartStrategy="drop"
als_estimator = ALS(
    userCol="passenger_hash_id",
    itemCol="dropoff_zone_id",
    ratingCol="trip_affinity_score",
    rank=16,
    maxIter=12,
    regParam=0.08,
    implicitPrefs=True,
    numUserBlocks=10,
    numItemBlocks=10,
    coldStartStrategy="drop",
    checkpointInterval=10,
)
```

| Lesson Directory | Architectural Focus | Key Estimators & Evaluators |
| :--- | :--- | :--- |
| `` `04.1_distributed_glm_tree_ensembles_and_survival_analysis` `` | Distributed IRLS, histogram trees & Weibull survival | `GeneralizedLinearRegression`, `RandomForestClassifier`, `GBTClassifier`, `AFTSurvivalRegression` |
| `` `04.2_serverless_l4_gpu_xgboost_and_probability_calibration` `` | Gang-scheduled L4 GPU boosting & reliability calibration | `SparkXGBClassifier`, `IsotonicRegression`, `BinaryClassificationEvaluator`, `RankingEvaluator` |
| `` `04.3_collaborative_filtering_als_clustering_fpm_and_tuning` `` | Blocked ALS, unsupervised clustering, FPM & parallel tuning | `ALS`, `KMeans`, `BisectingKMeans`, `LDA`, `FPGrowth`, `PrefixSpan`, `CrossValidator(parallelism=4)` |
| `` `04.4_legacy_mllib_rdd_to_spark4_connect_migration` `` | Serverless Batch RDD `pyspark.mllib` to `pyspark.ml` Connect parity | `LogisticRegressionWithLBFGS` vs. `pyspark.ml.classification.LogisticRegression` (`np.allclose`) |

## 7. Production Checklist & Official Documentation References

- [ ] Always disable dynamic allocation (`spark.dynamicAllocation.enabled=false`) before launching `SparkXGBClassifier` or `SparkXGBRegressor` on GPU workers.
- [ ] Omit `objective=` from `SparkXGBClassifier` and validate probability calibration (`Brier Score` & reliability curve) on imbalanced targets before threshold selection.
- [ ] Always configure `coldStartStrategy="drop"` on `ALS` inside `CrossValidator` and `TrainValidationSplit`.
- [ ] Set `parallelism=4` (bounded to avoid driver/catalog thread exhaustion) on `CrossValidator` to evaluate independent hyperparameter folds concurrently.

### Official Documentation Links
- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [XGBoost Distributed PySpark (`xgboost.spark`) Official Guide](https://xgboost.readthedocs.io/en/stable/tutorials/spark_estimator.html)
- [Google Cloud Dataproc Serverless GPUs & Dynamic Workload Scheduler](https://docs.cloud.google.com/dataproc-serverless/docs/guides/gpus)
