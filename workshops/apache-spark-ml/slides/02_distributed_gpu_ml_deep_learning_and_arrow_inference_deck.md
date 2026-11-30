---
marp: true
theme: default
paginate: true
---

# Deck 02 — Distributed GPU ML, Deep Learning & Arrow Inference

**Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering (`Modules 04–05`)**

- **Classical & Gradient Boosted ML:** `pyspark.ml` Classifiers/Regressors, `CrossValidator(parallelism=4)`, and L4 GPU `SparkXGBClassifier`
- **Collaborative Filtering & Migration:** Blocked `ALS` Matrix Factorization, `RankingEvaluator`, and Legacy `pyspark.mllib` Migration
- **Distributed Deep Learning:** `TorchDistributor` DDP, Multi-Node DeepSpeed ZeRO-2 (`dws_flex_start=True`), and Ray-on-Spark (`RayDP`)
- **Companion References:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) • [Cheatsheet 03](../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md) • [Cheatsheet 04](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md) • [Cheatsheet 06](../cheatsheets/06_mllib_to_spark4_migration.md)

---

## Slide 2 — Distributed Classical ML & Parallel Tuning (`04.1`)

- **Distributed Optimization Solvers (`pyspark.ml`):**
  - **OWL-QN / L-BFGS (`LogisticRegression`, `LinearRegression`, `LinearSVC`, `FMClassifier`):** Quasi-Newton gradient aggregation via `treeAggregate` in $O(\log P)$ communication depth.
  - **PLANET Tree Splitting (`RandomForest`, `GBT`, `DecisionTree`):** Quantile bin histograms (`maxBins=32`) evaluate split gains across features in a single pass per level.
- **Concurrent Hyperparameter Search (`CrossValidator`):**
  - Setting `parallelism=4` evaluates 4 `(fold, paramMap)` pairs concurrently across the Spark cluster.
  - Because the entire `Pipeline` sits inside `CrossValidator(estimator=pipeline, ...)`, preprocessors re-fit cleanly inside every training fold.

---

## Slide 3 — GPU-Accelerated XGBoost & Rabit AllReduce (`04.2`)

```mermaid
flowchart LR
    Part["Iceberg Feature Partitions"] -->|"Barrier Stage"| E1["Executor 1: L4 GPU<br/>Ellpack DeviceQuantileDMatrix"]
    Part -->|"Barrier Stage"| E2["Executor 2: L4 GPU<br/>Ellpack DeviceQuantileDMatrix"]
    E1 <-->|"Rabit Ring AllReduce (G, H)"| E2
```

```python
# Rabit AllReduce sums local gradient and Hessian curvature histograms across GPUs:
G, H = allreduce_sum(grad_bins), allreduce_sum(hess_bins)
leaf_weight = -G / (H + reg_lambda)
```

- **Mandatory Barrier & GPU Settings:**
  - `spark.dynamicAllocation.enabled=false` (prevents mid-ring executor preemption)
  - `tree_method="hist"`, `device="cuda"`, `num_workers=N_GPUS`
- **Go deeper:** [Calculus for learning (`00/02`)](../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) • [Trees, forests & boosting (`02/03`)](../../../learning/02-supervised-learning/03_trees_forests_and_boosting.ipynb)

---

## Slide 4 — `SparkXGBClassifier` Code Pattern (`04.2`)

```python
from xgboost.spark import SparkXGBClassifier

xgb_gpu = SparkXGBClassifier(
    features_col="features",
    label_col="high_tip",
    num_workers=2,
    tree_method="hist",
    device="cuda",          # Offloads quantile histograms to NVIDIA L4 GPU VRAM
    max_depth=6,
    learning_rate=0.08,
    n_estimators=200,
    eval_metric="aucpr",
)
xgb_model = xgb_gpu.fit(train_df)
scored_df = xgb_model.transform(test_df)
```

- When submitting via `submit_serverless_batch(..., enable_l4_gpu=True)`, `spark_ml_lab.batches` automatically enforces `spark.dynamicAllocation.enabled=false` and `spark.task.resource.gpu.amount=1.0` across the Rabit GPU training ring.

---

## Slide 5 — Blocked ALS Recommendation Systems & Cold-Start (`04.3`)

- **Implicit-Feedback Matrix Factorization (`ALS-WR`):** Scores user-item affinity as $\hat{p}_{ui} = \mathbf{u}_u^\top \mathbf{v}_i$ while weighting observed interactions by confidence and scaling `regParam` by positive interaction count $n_u$:

```python
c_ui = 1 + alpha * r_ui  # Hu-Koren-Volinsky implicit confidence (p_ui = 1 if r_ui > 0 else 0)
A_u = V.T @ V + (V_u * (c_ui - 1)[:, None]).T @ V_u + (reg_param * n_u) * np.eye(k)
u_u = np.linalg.solve(A_u, V_u.T @ c_ui)  # ALS-WR count-scaled ridge half-step
```

- **InBlock / OutBlock Routing & Cold-Start Guard:**
  - `ALS(numUserBlocks=10, numItemBlocks=10)` sends each unique factor vector at most once per target block instead of $O(|E|)$ times.
  - Set `coldStartStrategy="drop"` (default `"nan"`) before `RegressionEvaluator` (RMSE) or `RankingEvaluator` (`ndcgAtK`, `meanAveragePrecisionAtK`).
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) • [ALS-WR & implicit feedback (`concept_index.md`)](../../../learning/00-math-for-ai/concept_index.md#als-wr-and-implicit-feedback) • [Semantic search & NDCG (`08/04`)](../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb)

---

## Slide 6 — Unsupervised Clustering & Frequent Pattern Mining (`04.3`)

- **Scalable `KMeans||` & `BisectingKMeans`:**
  - `initMode="k-means||"` samples $O(k)$ candidates (a few rounds; initSteps defaults to 2) for near-optimal distributed centroid seeding.
  - Evaluate cluster separation with `ClusteringEvaluator(metricName="silhouette", distanceMeasure="cosine")`.
- **Topic Modeling (`LDA`) & Association Rules (`FPGrowth`, `PrefixSpan`):**
  - `LDA(k=10, optimizer="online")` discovers latent trip/merchant probability distributions via variational Bayes.
  - `FPGrowth(minSupport=0.02, minConfidence=0.3)` constructs distributed conditional FP-trees without candidate explosion.

---

## Slide 7 — Legacy `pyspark.mllib` RDD to Spark 4.x Connect Migration (`04.4`)

| Legacy `pyspark.mllib` Construct | Why It Fails on Spark Connect | Spark 4.x `pyspark.ml` Replacement |
| :--- | :--- | :--- |
| `sc.parallelize(...)` / `df.rdd` | Spark Connect has no `SparkContext` or RDD API | Native DataFrame operations & `pyspark.ml.functions` |
| `mllib.regression.LabeledPoint` | Python/JVM RDD wrapper object | DataFrame columns `label: Double`, `features: VectorUDT` |
| `mllib.classification.LogisticRegressionWithLBFGS` | Operates on `RDD[LabeledPoint]` | `pyspark.ml.classification.LogisticRegression` (`@try_remote_fit`) |
| `mllib.linalg.Vectors` | Incompatible `VectorUDT` type with `pyspark.ml` | `pyspark.ml.linalg.Vectors` + `array_to_vector` / `vector_to_array` |

- See [Cheatsheet 06 (`06_mllib_to_spark4_migration.md`)](../cheatsheets/06_mllib_to_spark4_migration.md) for the complete legacy migration mapping catalog.

---

## Slide 8 — `TorchDistributor` Gang-Scheduled PyTorch DDP (`05.1`)

```python
def train_ddp_worker(learning_rate: float, epochs: int) -> dict[str, float]:
    import os
    import torch
    import torch.distributed as dist

    backend = "nccl" if torch.cuda.is_available() else "gloo"
    dist.init_process_group(backend=backend)
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    # Construct DistributedDataParallel model, train, and save checkpoint on rank 0
    dist.destroy_process_group()
    return {"final_loss": 0.184}
```

- `TorchDistributor(num_processes=N, local_mode=False, use_gpu=True)` launches all $N$ ranks simultaneously via Spark Barrier Execution (`RDDBarrier`) and injects `MASTER_ADDR`, `MASTER_PORT`, `WORLD_SIZE`, `RANK`, and `LOCAL_RANK`.

---

## Slide 9 — Multi-Node DeepSpeed ZeRO-2 on DWS Flex Start L4 GPUs (`05.2`)

$$\text{VRAM}(\text{Baseline fp16 Adam}) = 16\Psi \text{ bytes} \implies \text{VRAM}(\text{ZeRO-2 across } N_g \text{ GPUs}) = \left(2 + \frac{14}{N_g}\right)\Psi \text{ bytes}$$

```python
zero1_gb = (4 + 12 / n_gpus) * psi_b  # shards fp32 AdamW states only (15.00 GB at 1.5B, 2 GPUs)
zero2_gb = (2 + 14 / n_gpus) * psi_b  # shards fp16 grads + AdamW states (13.50 GB vs. 24.00 GB DDP)
```

- **ZeRO Stage 2 Memory Sharding:**
  - Partitions fp32 master weights, fp32 momentum, fp32 variance ($12\Psi$ bytes), and fp16 gradients ($2\Psi$ bytes) across $N_g$ L4 GPUs (`13.50 GB` per GPU for $\Psi = 1.5\text{B}$ on $N_g = 2$ L4 GPUs).
- **DWS Flex Start Provisioning (`ensure_gce_gpu_cluster`):**
  - Requests `3.0-ml-ubuntu24` `g2-standard-8` (`nvidia-l4`) workers with `dws_flex_start=True`, `--max-idle=30m`, and `--no-address` across multi-region fallback (`us-central1` $\rightarrow$ `us-east4` $\rightarrow$ `us-west1` $\rightarrow$ `us-east1`).
- **Go deeper:** [Numerics & precision (`00/06`)](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb)

---

## Slide 10 — Ray-on-Spark (`RayDP`) Distributed Actors & HPO (`05.2`)

```mermaid
flowchart LR
    SparkDF["Spark Iceberg Feature DataFrame"] -->|"Zero-Copy Arrow Plasma"| RayObj["Ray Distributed Object Store"]
    RayObj -->|"Ray Data Shards"| Tune["Ray Tune ASHA Scheduler<br/>+ Ray Train Actor Workers"]
    Tune -->|"Best Checkpoint"| GCS["gs://my-project-id-spark-staging/models/"]
```

- **Why `RayDP`?**
  - Spark Barrier Execution is synchronous and symmetric.
  - `raydp.init_ray()` mounts an asynchronous Ray actor cluster directly inside Spark executors, enabling Asynchronous Successive Halving (`ASHA`) early stopping and stateful distributed actor pools without copying data out of the Spark cluster.

---

## Slide 11 — Zero-Copy Arrow Batch Inference & `ModelCache` (`05.3`)

```python
import numpy as np
from pyspark.ml.functions import predict_batch_udf
from pyspark.sql.types import FloatType

def make_predict_fn():
    model = WorkerModelCache.get("torch_tip_v1", load_torchscript_model)
    def predict(inputs: np.ndarray) -> np.ndarray:
        return model.score_numpy_batch(inputs).astype(np.float32)
    return predict

batch_udf = predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=2048, input_tensor_shapes=[[8]])
scored_df = test_df.withColumn("dl_score", batch_udf("feature_array"))
```

- **Why `predict_batch_udf` + `WorkerModelCache`?**
  - Loads weights **once per Python worker process** (`O(1)` per executor) and streams `2,048`-row Arrow tensor batches directly into PyTorch/ONNX C++ kernels.

---

## Slide 12 — Modules 04–05 Performance & FinOps Checklist

1. **Always Disable Dynamic Allocation for Barrier Jobs:** Set `spark.dynamicAllocation.enabled=false` before calling `SparkXGBClassifier.fit(...)` or `TorchDistributor(...).run(...)`.
2. **Enforce Fractional/Whole GPU Task Scheduling:** Set `spark.executor.resource.gpu.amount=1` and `spark.task.resource.gpu.amount=1.0` so barrier tasks map $1:1$ to physical L4 GPUs.
3. **Never Load Model Weights Inside Row UDFs:** Always pair `predict_batch_udf` with a process-level `ModelCache` singleton.
4. **Deterministic GPU Cluster Teardown:** Tear down GCE L4 GPU clusters immediately after `05.2` / `05.3` using `teardown_owner("m5_05_2")` or `python infra/teardown_lakehouse.py`.
