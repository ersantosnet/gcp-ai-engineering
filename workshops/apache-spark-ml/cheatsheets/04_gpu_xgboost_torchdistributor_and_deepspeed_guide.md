# Cheatsheet 04: Distributed L4 GPU `SparkXGBClassifier`, `TorchDistributor` DDP, `DeepspeedTorchDistributor` ZeRO-2 & `venv-pack` Reference

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 04](../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) | [Architecture 05](../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)

## 1. Distributed GPU Training Frameworks Comparison Matrix

| Dimension | `SparkXGBClassifier` / `SparkXGBRegressor` (`04.2`) | `TorchDistributor` PyTorch DDP (`05.1`) | `DeepspeedTorchDistributor` ZeRO-2 (`05.2`) | Ray-on-Spark (`raydp`) (`05.2`) |
| :--- | :--- | :--- | :--- | :--- |
| **Target GCP Runtime** | Dataproc Serverless L4 GPU Batch (`runtime_version="3.0"`) | Dataproc Serverless L4 GPU Batch or `3.0-ml-ubuntu24` GCE L4 GPU | Auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU (`--max-idle=30m`) | Auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU (`--max-idle=30m`) |
| **Collective Backend** | Rabit Tracker + NVIDIA NCCL `AllReduce` | Spark Barrier Stage + PyTorch `nccl` `DistributedDataParallel` | DeepSpeed NCCL `Reduce-Scatter` + `All-Gather` | Ray Actors + Shared-Memory Plasma Store |
| **Dynamic Allocation** | **MUST be `false`** (`spark.dynamicAllocation.enabled=false`) | **MUST be `false`** (`spark.dynamicAllocation.enabled=false`) | **MUST be `false`** (`spark.dynamicAllocation.enabled=false`) | **MUST be `false`** during active Ray cluster lifecycle |
| **Local Mode Flag** | `device="cuda"` / `use_gpu=True` | **`local_mode=False`, `use_gpu=True` (AST enforced)** | **`localMode=False`, `useGpu=True` (AST enforced)** | `raydp.init_spark(...)` on executor containers |
| **GPU VRAM Profile** | Quantile histogram bins (`DeviceQuantileDMatrix`) | Full replica ($16\Psi$ bytes/GPU for FP16 Adam) | **Sharded optimizer + gradients** ($2\Psi + \frac{14\Psi}{N_{\text{GPU}}}$ bytes/GPU) | Configurable fractional GPU per Ray Actor (`num_gpus=0.5`) |

## 2. Serverless L4 GPU `SparkXGBClassifier` Recipe & Pitfalls (`Lesson 04.2`)

```python
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F
from xgboost.spark import SparkXGBClassifier

# 1. Required Spark properties for 2-worker L4 GPU gang scheduling:
GPU_SPARK_CONF = {
    "spark.dataproc.driver.compute.tier": "premium",
    "spark.dataproc.executor.compute.tier": "premium",
    "spark.dataproc.executor.resource.accelerator.type": "l4",
    "spark.dynamicAllocation.enabled": "false",
    "spark.executor.instances": "2",
    "spark.executor.cores": "4",
    "spark.executor.memory": "16g",
    "spark.executor.resource.gpu.amount": "1",
    "spark.task.resource.gpu.amount": "1.0",
}

# 2. Define GPU SparkXGBClassifier (CRITICAL: Do NOT pass objective=... explicitly!)
assembler = VectorAssembler(
    inputCols=["trip_distance", "fare_amount", "hour_of_day", "zone_target_enc"],
    outputCol="features",
    handleInvalid="keep",
)
xgb_classifier = SparkXGBClassifier(
    features_col="features",
    label_col="high_tip_label",
    num_workers=2,
    device="cuda",
    tree_method="hist",
    max_depth=6,
    learning_rate=0.08,
    n_estimators=150,
    subsample=0.8,
    colsample_bytree=0.8,
    eval_metric="aucpr",
    missing=float("nan"),
)

xgb_pipeline = Pipeline(stages=[assembler, xgb_classifier])
xgb_model = xgb_pipeline.fit(train_df)
preds_df = xgb_model.transform(test_df).withColumn("prob_pos", vector_to_array(F.col("probability"))[1])
```

> [!WARNING]
> **Two Classic `SparkXGBClassifier` Production Traps:**
> 1. **Passing `objective="binary:logistic"`:** Raises `ValueError: Please do not set objective for SparkXGBClassifier`. Let `SparkXGBClassifier` infer binary vs. multiclass objective automatically.
> 2. **Leaving `spark.dynamicAllocation.enabled=true`:** Causes the Rabit/NCCL communicator to hang indefinitely waiting for `num_workers` barrier tasks when dynamic allocation scales executors mid-job.

## 3. `TorchDistributor` Multi-GPU DDP Recipe (`Lesson 05.1`)

```python
from pyspark.ml.torch.distributor import TorchDistributor

def train_pytorch_ddp(lr: float = 1e-3, epochs: int = 5) -> dict[str, float]:
    import os
    import torch
    import torch.distributed as dist
    import torch.nn as nn
    from torch.nn.parallel import DistributedDataParallel as DDP

    dist.init_process_group(backend="nccl")
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    rank = int(os.environ.get("RANK", "0"))
    torch.cuda.set_device(local_rank)
    device = torch.device(f"cuda:{local_rank}")

    model = nn.Sequential(
        nn.Linear(16, 64),
        nn.GELU(),
        nn.Linear(64, 1),
    ).to(device)
    ddp_model = DDP(model, device_ids=[local_rank])
    optimizer = torch.optim.AdamW(ddp_model.parameters(), lr=lr)
    loss_fn = nn.BCEWithLogitsLoss()

    # Synthetic/sharded batch loop per rank
    x = torch.randn(256, 16, device=device)
    y = torch.randint(0, 2, (256, 1), dtype=torch.float32, device=device)
    final_loss = 0.0
    for _ in range(epochs):
        optimizer.zero_grad()
        loss = loss_fn(ddp_model(x), y)
        loss.backward()
        optimizer.step()
        final_loss = float(loss.detach().cpu().item())

    dist.destroy_process_group()
    return {"rank": rank, "final_loss": final_loss}

# AST Gate: local_mode=False and use_gpu=True are strictly required!
metrics = TorchDistributor(
    num_processes=2,
    local_mode=False,
    use_gpu=True,
).run(train_pytorch_ddp, 1e-3, 5)
```

## 4. `DeepspeedTorchDistributor` ZeRO-2 on Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU (`Lesson 05.2`)

```python
from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor

ZERO_STAGE_2_CONFIG = {
    "train_batch_size": 256,
    "train_micro_batch_size_per_gpu": 128,
    "gradient_accumulation_steps": 1,
    "optimizer": {"type": "AdamW", "params": {"lr": 1e-3, "weight_decay": 0.01}},
    "fp16": {"enabled": True, "loss_scale": 0, "initial_scale_power": 12},
    "zero_optimization": {
        "stage": 2,
        "allgather_partitions": True,
        "allgather_bucket_size": 5e7,
        "overlap_comm": True,
        "reduce_scatter": True,
        "reduce_bucket_size": 5e7,
        "contiguous_gradients": True,
    },
}

# AST Gate: localMode=False and useGpu=True are strictly required!
distributor = DeepspeedTorchDistributor(
    numProcesses=2,
    localMode=False,
    useGpu=True,
    deepspeedConfig=ZERO_STAGE_2_CONFIG,
)
```

### Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU Lifecycle (`spark_ml_lab.batches`)
1. **Provision with Hardware Auto-Expiration:** `ensure_gce_gpu_cluster(cluster_name="spark-ml-gce-l4", max_idle="1800s")` creates a 1-master + 2-worker `g2-standard-8` (NVIDIA L4 GPU) cluster on `3.0-ml-ubuntu24` with `--no-address` (Private Google Access subnet) and records it in `.spark_ml_lab_state.json`.
2. **Execute & Immediately Delete:** As soon as Lesson `05.2` finishes capturing sanitized outputs, `delete_gce_gpu_cluster()` deletes the cluster and marks the ledger entry `TERMINATED`.

## 5. Immutable `venv-pack` Dependency Packaging (`infra/build_venv_archive.py`)

To ship custom Python wheels to Dataproc Serverless workers without runtime PyPI downloads:
```bash
# Preview or build the relocatable venv archive and upload to gs://my-project-id-spark-staging/envs/
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/build_venv_archive.py --dry-run
```
Attach to Serverless Batches via:
- `spark.dataproc.python.environment.uri = gs://my-project-id-spark-staging/envs/spark_ml_env.tar.gz#environment`
- `spark.pyspark.python = ./environment/bin/python`

## 6. Official Documentation References

- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Google Cloud Dataproc Serverless GPUs Documentation](https://docs.cloud.google.com/dataproc-serverless/docs/guides/gpus)
- [Google Cloud Dataproc Compute Engine GPU & ML VM Images (`3.0-ml-ubuntu24`)](https://docs.cloud.google.com/dataproc/docs/concepts/compute/gpus)
- [DeepSpeed ZeRO Stage 1, 2 & 3 Configuration Reference](https://www.deepspeed.ai/docs/config-json/)
