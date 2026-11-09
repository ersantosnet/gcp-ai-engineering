# Architecture Blueprint 05: Gang-Scheduled PyTorch DDP (`TorchDistributor`), DeepSpeed ZeRO-2, Ray-on-Spark (`RayDP`) & Zero-Copy Arrow `ModelCache` Topology

> **Scope:** Module 05 (`` `05_distributed_deep_learning_and_inference` ``) — `TorchDistributor` over Spark Barrier Stages (`mapInArrow(barrier=True)` + `NCCL`), Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU `DeepspeedTorchDistributor` ZeRO-2 & YARN `cgroups v2` Isolation, Ray-on-Spark (`raydp`), and Zero-Copy Arrow `predict_batch_udf` + `ModelCache`
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md` `` | [Cheatsheet 04](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)

## 1. Architectural Context: Bridging Lakehouse ETL and Multi-GPU Deep Learning

Enterprise deep learning pipelines traditionally suffer from a costly **two-cluster handoff**: data engineers run PySpark on a CPU cluster to materialize terabytes of intermediate Parquet files to Cloud Storage, and ML engineers spin up a separate Kubernetes/Slurm GPU cluster to read those files back into PyTorch. This dual-infrastructure pattern duplicates storage I/O, complicates credential governance, and breaks single-DAG lineage.

Apache Spark 4.x unifies data preparation, distributed GPU training, and high-throughput batch inference inside a single pipeline using three core architectures:
1. **`pyspark.ml.torch.distributor.TorchDistributor`:** Launches gang-scheduled PyTorch `DistributedDataParallel` (DDP) processes across NVIDIA L4 GPU executors using Spark's **Barrier Execution Mode** (`RDDBarrier` / `mapInArrow(barrier=True)`) and NVIDIA **NCCL** ring-allreduce.
2. **`pyspark.ml.deepspeed.deepspeed_distributor.DeepspeedTorchDistributor` & Ray-on-Spark (`raydp`):** Shards optimizer states, gradients, and model parameters across L4 GPUs using **DeepSpeed ZeRO-2** on auto-expiring **Dataproc GCE `3.0-ml-ubuntu24` L4 GPU clusters** (`--max-idle=30m`) with Linux **`cgroups v2`** GPU device isolation.
3. **`pyspark.ml.functions.predict_batch_udf` + `ModelCache`:** Streams zero-copy Apache Arrow `RecordBatch` tensors directly from Spark executors into worker-singleton GPU/CPU PyTorch models for high-throughput batch inference.

## 2. `TorchDistributor` Barrier Stage & NCCL Ring-AllReduce Topology

```mermaid
sequenceDiagram
    autonumber
    participant Driver as "Spark Driver / Connect Server<br/>(TorchDistributor)"
    participant Barrier as "Spark Barrier TaskCoordinator<br/>(mapInArrow(barrier=True))"
    participant W0 as "Worker Rank 0 (NVIDIA L4 GPU)<br/>MASTER_ADDR:MASTER_PORT"
    participant W1 as "Worker Rank 1 (NVIDIA L4 GPU)<br/>Peer Rank 1"
    participant GCS as "Cloud Storage Model Registry<br/>(gs://my-project-id-lakehouse/models/)"

    Driver->>Barrier: "1. Request gang allocation of N=2 GPU barrier tasks (local_mode=False, use_gpu=True)"
    Barrier->>W0: "Launch Task 0 (CUDA_VISIBLE_DEVICES=0) & query local IP"
    Barrier->>W1: "Launch Task 1 (CUDA_VISIBLE_DEVICES=0)"
    W0->>Barrier: "context.allGather(rank0_ip_port) via BarrierTaskContext"
    Barrier-->>W1: "Broadcast MASTER_ADDR, MASTER_PORT, WORLD_SIZE=2, RANK=1"
    W0->>W0: "2. dist.init_process_group(backend='nccl', rank=0, world_size=2)"
    W1->>W1: "2. dist.init_process_group(backend='nccl', rank=1, world_size=2)"
    loop "For each mini-batch of Lakehouse Arrow shards"
        W0->>W0: "Forward pass + loss.backward() on GPU 0"
        W1->>W1: "Forward pass + loss.backward() on GPU 1"
        W0->>W1: "3. NCCL Ring-AllReduce bucketed FP16/BF16 gradients"
        W1->>W0: "3. NCCL Ring-AllReduce bucketed FP16/BF16 gradients"
        W0->>W0: "optimizer.step() synchronous weight update"
        W1->>W1: "optimizer.step() synchronous weight update"
    end
    W0->>GCS: "4. Rank 0 saves checkpoint & state_dict to GCS"
    W0->>W1: "dist.destroy_process_group() clean teardown"
```

### Mandatory AST Enforcement: `local_mode=False` and `localMode=False`
- Running `TorchDistributor(num_processes=2, local_mode=True, ...)` or `DeepspeedTorchDistributor(..., localMode=True)` spawns all training processes on the **Spark Driver node** instead of the distributed executor pool, exhausting driver memory and leaving worker GPUs 100% idle.
- Both `tools/verify_workshop.py` and the E2E test suite enforce an AST contract across `workshops/apache-spark-ml/`: every call to `TorchDistributor` MUST explicitly pass `local_mode=False` and `use_gpu=True`, and every call to `DeepspeedTorchDistributor` MUST explicitly pass `localMode=False` and `useGpu=True`.

## 3. Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU Cluster: DeepSpeed ZeRO-2 & YARN `cgroups v2` Topology

Why does Lesson `05.2` (`DeepspeedTorchDistributor` + `RayDP`) target an auto-expiring **Dataproc on Compute Engine `3.0-ml-ubuntu24` L4 GPU cluster** while the other 24 lessons run on Dataproc Serverless?
1. **Pre-Compiled Native C++/CUDA Extensions:** DeepSpeed (`deepspeed >= 0.17.2`) compiles custom CUDA/C++ kernels (`FusedAdam`, `CPUAdam`, ZeRO communication buffers) tied to the system's CUDA toolkit (`CUDA 12.x`), `nccl`, and `libtorch` ABI. The **`3.0-ml-ubuntu24`** VM image ships with pre-compiled `torch`, `deepspeed`, `accelerate`, and NVIDIA L4 drivers validated against Spark `4.1.2`.
2. **YARN `cgroups v2` Device Isolation:** On multi-GPU or containerized YARN nodes, YARN configures Linux **`cgroups` (`cgroups v2`)** (`yarn.nodemanager.linux-container-executor.cgroups.v2.enabled=true`) and `gpu-discovery.sh` so each executor container sees only its assigned `/dev/nvidia*` device minor number, preventing cross-task VRAM contention.
3. **Strict FinOps Auto-Expiration (`--max-idle=30m` & `--no-address`):** Provisioned via `spark_ml_lab.batches.ensure_gce_gpu_cluster()` on the private PGA subnet (`--no-address`), recorded immediately in `.spark_ml_lab_state.json`, configured with `max_idle="1800s"` (`--max-idle=30m`), and deleted deterministically via `delete_gce_gpu_cluster()` immediately after execution.

```mermaid
flowchart TB
    subgraph ZeROMemory["1. DeepSpeed ZeRO-2 Memory Partitioning Across N=2 L4 GPUs (24 GB VRAM Each)"]
        Z0["Standard DDP (Replicated on Every GPU):<br/>Params (2 Psi) + Grads (2 Psi) + Adam States (12 Psi) = 16 Psi bytes/GPU"]
        Z1["ZeRO Stage 1 (Optimizer State Sharding):<br/>2 Psi + 2 Psi + (12 Psi / N_GPU) bytes/GPU"]
        Z2["ZeRO Stage 2 (Optimizer + Gradient Sharding):<br/>2 Psi + ((2 Psi + 12 Psi) / N_GPU) bytes/GPU -> 56% VRAM Reduction at N=2"]
        Z0 --> Z1 --> Z2
    end

    subgraph GCECluster["2. Auto-Expiring 3.0-ml-ubuntu24 GCE L4 GPU Cluster (max_idle=1800s, --no-address)"]
        M["Master Node (g2-standard-8, 1x L4 GPU)<br/>Spark Driver + Ray Head + DeepspeedTorchDistributor"]
        E0["Worker 0 (g2-standard-8, 1x L4 GPU)<br/>YARN cgroups v2 /dev/nvidia0 + ZeRO-2 Shard 0"]
        E1["Worker 1 (g2-standard-8, 1x L4 GPU)<br/>YARN cgroups v2 /dev/nvidia0 + ZeRO-2 Shard 1"]
        M <-->|"NCCL Reduce-Scatter + All-Gather"| E0 & E1
    end
```

## 4. Zero-Copy Arrow Batch Inference (`predict_batch_udf` + `ModelCache`)

Once a PyTorch or DeepSpeed model is trained and saved to Cloud Storage, scoring tens of millions of Lakehouse rows requires eliminating per-row model loading and Python pickling overhead:

```mermaid
flowchart LR
    subgraph BadUDF["1. Anti-Pattern: Row-at-a-Time @udf + Per-Batch torch.load()"]
        B1["Deserialize UnsafeRow -> Pickle 1 Row to Python"]
        B2["Reload model.pt from disk on every batch (500ms I/O stall)"]
        B3["Batch size = 1 on GPU -> < 3% CUDA SM utilization"]
        B1 --> B2 --> B3
    end

    subgraph GoodArrow["2. Production Pattern: predict_batch_udf + Worker-Singleton ModelCache"]
        G1["Spark Tungsten -> Arrow RecordBatch (batch_size=1024)"]
        G2["predict_batch_udf zero-copy NumPy/Tensor view"]
        G3["ModelCache.get_or_load('tower_v1', loader_fn)<br/>Loads weights ONCE per Python worker process"]
        G4["torch.inference_mode() + FP16 vector batch forward pass<br/>(> 40x higher throughput)"]
        G1 --> G2 --> G3 --> G4
    end
```

## 5. Distributed Deep Learning & Batch Inference Decision Matrix

| Framework / API | Primary Use Case | Target Compute Runtime | Memory & Communication Model | Key Configuration Parameters |
| :--- | :--- | :--- | :--- | :--- |
| **`TorchDistributor`** | Multi-GPU PyTorch DDP tabular/multimodal neural network training (`05.1`) | Dataproc Serverless L4 GPU Batch or `3.0-ml-ubuntu24` GCE L4 GPU | Replicated model parameters; NCCL Ring-AllReduce gradients | `num_processes=2`, `local_mode=False`, `use_gpu=True` |
| **`DeepspeedTorchDistributor`** | Large embedding towers, transformer fine-tuning exceeding single-GPU VRAM (`05.2`) | Auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU cluster (`--max-idle=30m`) | **ZeRO-2** sharded optimizer states & gradients (`Reduce-Scatter` + `All-Gather`) | `numProcesses=2`, `localMode=False`, `useGpu=True`, `deepspeedConfig=zero2_dict` |
| **Ray-on-Spark (`raydp`)** | Asynchronous hyperparameter sweeping (Ray Tune) & reinforcement/actor workloads (`05.2`) | Auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU cluster | Ray Object Store (`plasma` shared memory) co-located on Spark executors | `raydp.init_spark(app_name, num_executors=2, executor_cores=4)` |
| **`predict_batch_udf` + `ModelCache`** | High-throughput batch scoring of 10M+ Lakehouse rows into Iceberg/BigQuery (`05.3`) | Managed Spark `3.0` Connect or Serverless L4 GPU Batch | Zero-copy Arrow `RecordBatch` -> worker-singleton `ModelCache` dictionary | `return_type=ArrayType(FloatType())`, `batch_size=1024`, `torch.inference_mode()` |

## 6. Reference Code Blueprint & Module 05 Lesson Alignment

```python
import numpy as np
from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor
from pyspark.ml.functions import predict_batch_udf
from pyspark.ml.torch.distributor import TorchDistributor
from pyspark.sql.types import FloatType

# 1. Gang-scheduled PyTorch DDP on Serverless L4 GPUs (local_mode=False mandatory)
ddp_result = TorchDistributor(
    num_processes=2,
    local_mode=False,
    use_gpu=True,
).run(train_tabnet_ddp, learning_rate=1e-3, epochs=5)

# 2. DeepSpeed ZeRO-2 on 3.0-ml-ubuntu24 GCE L4 GPU cluster (localMode=False mandatory)
zero2_cfg = {
    "train_batch_size": 256,
    "fp16": {"enabled": True},
    "zero_optimization": {"stage": 2, "overlap_comm": True, "contiguous_gradients": True},
}
ds_result = DeepspeedTorchDistributor(
    numProcesses=2,
    localMode=False,
    useGpu=True,
    deepspeedConfig=zero2_cfg,
).run(train_deepspeed_tower)

# 3. Zero-copy Arrow predict_batch_udf with worker-singleton ModelCache
def make_predict_fn():
    model = ModelCache.get_or_load("fare_tower_v1", load_torch_tower_on_worker)
    def predict(inputs: np.ndarray) -> np.ndarray:
        return score_numpy_batch(model, inputs).astype(np.float32)
    return predict

batch_score_udf = predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=1024, input_tensor_shapes=[[8]])
```

| Lesson Directory | Architectural Focus | Key Deep Learning & Arrow Primitives |
| :--- | :--- | :--- |
| `` `05.1_serverless_l4_gpu_torchdistributor_ddp` `` | Gang-scheduled PyTorch DDP over Spark barrier stages & NCCL | `TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)` |
| `` `05.2_gce_l4_gpu_deepspeed_zero_and_ray_on_spark` `` | Auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU ZeRO-2 & Ray-on-Spark | `DeepspeedTorchDistributor(localMode=False, useGpu=True)`, `raydp`, YARN `cgroups v2` |
| `` `05.3_arrow_predict_batch_udf_modelcache_and_image_schema` `` | Zero-copy Arrow batch inference, worker-singleton `ModelCache` & vision | `predict_batch_udf`, `ModelCache`, `ImageSchema`, `torch.inference_mode()` |

## 7. Production Checklist & Official Documentation References

- [ ] Always verify `local_mode=False` (on `TorchDistributor`) and `localMode=False` (on `DeepspeedTorchDistributor`) so training runs on the distributed GPU executors rather than the driver.
- [ ] Wrap inference forward passes inside `with torch.inference_mode():` inside `predict_batch_udf` and cache loaded model weights in a process-level `ModelCache` singleton keyed by `(model_uri, device)`.
- [ ] Always tear down the `3.0-ml-ubuntu24` GCE L4 GPU cluster immediately after Lesson `05.2` completes (`delete_gce_gpu_cluster()`) and verify `--max-idle=30m` is set as a hardware failsafe.

### Official Documentation Links
- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Google Cloud Dataproc ML VM Image (`3.0-ml-ubuntu24`) & GPU Configuration](https://docs.cloud.google.com/dataproc/docs/concepts/compute/gpus)
- [DeepSpeed ZeRO (Zero Redundancy Optimizer) Architecture Documentation](https://www.deepspeed.ai/tutorials/zero/)
