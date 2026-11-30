# Lesson 05.2 — Multi-Node DeepSpeed ZeRO-2 & Ray-on-Spark (`RayDP`) on Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU Clusters

> **Module**: [`05_distributed_deep_learning_and_inference`](../README.md) · **Runtime**: Auto-Expiring Dataproc on Compute Engine `3.0-ml-ubuntu24` (`g2-standard-8` NVIDIA L4 GPUs, `--max-idle=30m` / `1800s`, `--no-address` / `internal_ip_only=True`) · **Track**: PySpark 4.x `DeepspeedTorchDistributor` (ZeRO Stage 2) + `RayDP` (`raydp`) Actor Mesh

---

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. **Quantify the Model-State Memory Wall ($16\Psi$ vs. $(2 + 14 / N_g)\Psi$)** and explain why standard PyTorch `DistributedDataParallel` (DDP) fails with CUDA Out-Of-Memory (OOM) once mixed-precision model parameters ($\Psi$) plus FP32 AdamW optimizer states exceed the `24 GB` VRAM ceiling of a single NVIDIA L4 GPU.
2. **Enforce the Strict CamelCase `DeepspeedTorchDistributor` API Contract** (`from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor` with `numGpus=2, nnodes=1, localMode=False, useGpu=True, deepspeedConfig=...`), avoiding the two most common PySpark 4.x pitfalls: importing from the wrong module or passing snake_case `local_mode`.
3. **Provision and Deterministically Tear Down Ephemeral `3.0-ml-ubuntu24` L4 GPU Clusters** via `build_gce_gpu_cluster_spec`, `ensure_gce_gpu_cluster`, `delete_gce_gpu_cluster`, and `teardown_owner` inside a `try / finally` block with triple defense-in-depth (`--max-idle=30m` / `1800s`, `--max-age=7200s`, and explicit `delete_gce_gpu_cluster`).
4. **Architect Linux YARN `cgroups v2` GPU Isolation & `RayDP` (`raydp`) Actor Meshes** on Ubuntu 24.04 (`3.0-ml-ubuntu24`) with zero-copy `/dev/shm` Arrow Plasma shared memory and internal-IP-only (`--no-address` / `internal_ip_only=True`) Private Google Access networking.

---

## 2. Why Auto-Expiring Dataproc on Compute Engine (`3.0-ml-ubuntu24`) Instead of Serverless Spark?

While Dataproc Serverless for Apache Spark (`2.3-ml` / `1.3-ml` with L4 GPUs) is the primary runtime for single-stage `SparkXGBClassifier` and standard PyTorch DDP (`TorchDistributor` in Lesson `05.1`), multi-node **DeepSpeed ZeRO** and **Ray-on-Spark (`RayDP`)** require capabilities that go beyond serverless container sandboxes:

| Architectural Requirement | Dataproc Serverless GPU Batch (`05.1`) | Dataproc on Compute Engine `3.0-ml-ubuntu24` (`05.2`) |
| :--- | :--- | :--- |
| **SSH / `pdsh` Multi-Node Launcher** | Not exposed between serverless executor containers | Supported across persistent YARN worker nodes for DeepSpeed multi-node `deepspeed.launcher` |
| **Custom C++/CUDA JIT Extension Compilation** | Read-only container image without nvcc JIT headers | Full CUDA 12.x toolkit + `ninja` C++ JIT compilation for DeepSpeed fused Adam / ZeRO kernels |
| **`/dev/shm` Shared-Memory Plasma Store (`RayDP`)** | Fixed serverless container `/dev/shm` allocation | Configurable high-capacity `/dev/shm` tmpfs (`>= 30%` host RAM) for zero-copy Ray Object Store |
| **YARN `cgroups v2` Device Isolation** | Managed container runtime | Native Ubuntu 24.04 (`3.0-ml-ubuntu24`) `cgroups v2` hierarchy binding `yarn.io/gpu` devices cleanly |
| **Lifecycle & Cost Protection** | Auto-terminates on batch exit | Enforced via `--max-idle=30m` (`1800s`), `--max-age=2h` (`7200s`), and `finally: delete_gce_gpu_cluster(...)` |

---

## 🧠 Intuition First

### Mixed-Precision Memory Wall & DeepSpeed ZeRO Sharding
- **What it does:** Partitions redundant `FP32` AdamW optimizer states ($12\Psi$ bytes) and `BF16` gradients ($2\Psi$ bytes) across $N_g$ GPUs instead of replicating full training state on every worker.
- **Why you care:** Mixed-precision AdamW in standard DDP stores $16\Psi$ bytes per GPU (`2` bytes `BF16` params + `2` bytes `BF16` grads + `4` bytes `FP32` master weights + `8` bytes `FP32` Adam moments $m_t, v_t$). At $\Psi = 1.5\text{B}$ parameters, static state alone hits **`24.00 GB`**, exhausting a `24 GB` NVIDIA L4 GPU before allocating activations or CUDA context.
- **Knob to turn:** `"stage": 2` inside `zero_optimization` passed to `DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True, deepspeedConfig=zero2_cfg)` (from `pyspark.ml.deepspeed.deepspeed_distributor`). Watch the camelCase trap: `DeepspeedTorchDistributor` defaults `localMode=True` (driver-only) and rejects `TorchDistributor`'s snake_case `local_mode`. Stage 2 frees `43.8%` of state VRAM at 2 GPUs with zero extra forward communication, whereas Stage 3 shards parameters too at ~`1.5x` network volume.
- **Formula:**
  $$M_{\text{ZeRO-2}}(\Psi, N_g) = \left(2 + \frac{14}{N_g}\right)\Psi \quad \text{bytes per GPU} \quad (\text{vs. } 16\Psi \text{ in DDP})$$
- **Python intuition:**
  ```python
  ddp_gb = 16.0 * params_b                    # 2 BF16 params + 2 BF16 grads + 12 FP32 AdamW
  zero1_gb = (4.0 + 12.0 / n_gpus) * params_b  # shard FP32 optimizer states (12 * Psi)
  zero2_gb = (2.0 + 14.0 / n_gpus) * params_b  # shard BF16 grads + FP32 optimizer states
  zero3_gb = (16.0 / n_gpus) * params_b        # shard params + grads + optimizer states
  ```
- **Worked example:** Static model-state VRAM per GPU for a `1.5B`-parameter `BF16` + `AdamW` model across $N_g = 2$ NVIDIA L4 GPUs (`2 × g2-standard-8`, `24.00 GB` physical VRAM per GPU):

| Strategy | Sharded Buffers | Per-GPU Sizing Rule | Static VRAM (`1.5B`, `2` GPUs) | Savings vs. DDP | L4 (`24 GB`) Fit |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Standard DDP** | None (full replica) | `16 * params_b` | **`24.00 GB`** | `0.0%` | OOM before activations |
| **ZeRO Stage 1** | `FP32` AdamW (`12 * Psi`) | `(4 + 12 / n_gpus) * params_b` | **`15.00 GB`** | `37.5%` | Tight (`9.00 GB` left) |
| **ZeRO Stage 2** | Grads + AdamW (`14 * Psi`) | `(2 + 14 / n_gpus) * params_b` | **`13.50 GB`** | `43.8%` | Fits (`10.50 GB` headroom) |
| **ZeRO Stage 3** | All states (`16 * Psi`) | `(16 / n_gpus) * params_b` | **`12.00 GB`** | `50.0%` | Fits (`1.5x` comm cost) |

- **Go deeper:** [Numerics and precision (`00/06`)](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md#numerics-and-systems) · [Optimizer zoo — AdamW state (`04/04`)](../../../../learning/04-gradient-descent/04_optimizer_zoo.ipynb) · [Distributed training on GCP (`06/08`)](../../../../learning/06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb) · [Quantization from scratch (`17/02`)](../../../../learning/17-inference-optimization-and-serving/02_quantization_from_scratch.ipynb) · [Folder 17 README](../../../../learning/17-inference-optimization-and-serving/README.md)

---

## 4. Architecture Diagram — `DeepspeedTorchDistributor` & `RayDP` on `3.0-ml-ubuntu24`

```mermaid
flowchart TB
    subgraph Lifecycle["Triple-Guarded Ephemeral GCE GPU Lifecycle (spark_ml_lab)"]
        PRE["verify_gcp_preflight(require_gpu=True)<br/>build_gce_gpu_cluster_spec(image_version='3.0-ml-ubuntu24')"]
        CREATE["ensure_gce_gpu_cluster()<br/>g2-standard-8 (NVIDIA L4) · internal_ip_only=True (--no-address)<br/>max_idle_seconds=1800 (--max-idle=30m)"]
        TEARDOWN["finally: if teardown_owner:<br/>delete_gce_gpu_cluster()"]
    end

    subgraph Driver["Dataproc Driver Node (3.0-ml-ubuntu24)"]
        DS["DeepspeedTorchDistributor(<br/>  numGpus=2, nnodes=1,<br/>  localMode=False, useGpu=True,<br/>  deepspeedConfig=zero2_cfg<br/>)"]
        RAY["RayDP Bridge (raydp.init_spark)<br/>Arrow Plasma Object Store (/dev/shm)"]
    end

    subgraph Workers["YARN cgroups v2 L4 GPU Workers (2x g2-standard-8)"]
        W0["Worker Rank 0 (cuda:0)<br/>Full BF16 Params (2Ψ)<br/>Shard 0 of Grads + FP32 Adam (14Ψ / N)"]
        W1["Worker Rank 1 (cuda:0)<br/>Full BF16 Params (2Ψ)<br/>Shard 1 of Grads + FP32 Adam (14Ψ / N)"]
        W0 <-->|"NCCL Reduce-Scatter (Grads)<br/>+ All-Gather (Updated Weights)"| W1
    end

    PRE --> CREATE --> DS
    CREATE --> RAY
    DS -->|"Barrier Stage Launch"| W0
    DS -->|"Barrier Stage Launch"| W1
    RAY -->|"Zero-Copy Arrow Shards"| W0
    RAY -->|"Zero-Copy Arrow Shards"| W1
    W0 --> TEARDOWN
    W1 --> TEARDOWN
```

---

## 5. Strict PySpark 4.x `DeepspeedTorchDistributor` Contract

### 5.1 Module Path & CamelCase Keyword Invariant

In Apache Spark 4.x, `DeepspeedTorchDistributor` lives in its own dedicated package (`pyspark.ml.deepspeed.deepspeed_distributor`) and uses **camelCase** keyword parameters — unlike `TorchDistributor` (`pyspark.ml.torch.distributor`), which uses `snake_case`:

| Attribute | `TorchDistributor` (`05.1`) | `DeepspeedTorchDistributor` (`05.2`) |
| :--- | :--- | :--- |
| **Canonical Import Path** | `from pyspark.ml.torch.distributor import TorchDistributor` | `from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor` |
| **GPU / Process Count** | `num_processes=2` | `numGpus=2, nnodes=1` |
| **Cluster Executor Mode** | `local_mode=False` (snake_case) | `localMode=False` (**camelCase**) |
| **GPU Scheduling Flag** | `use_gpu=True` (snake_case) | `useGpu=True` (**camelCase**) |
| **Framework Config** | N/A | `deepspeedConfig=zero2_cfg` (dict or JSON path) |

> **Critical Anti-Patterns Caught by Our Verification Suite:**
> 1. **Never** write `from pyspark.ml.torch.distributor import DeepspeedTorchDistributor` — that raises `ImportError`.
> 2. **Never** pass `local_mode=False` (snake_case) or `localMode=True` to `DeepspeedTorchDistributor(...)`. Always pass `localMode=False, useGpu=True`.

```python
from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor

zero2_cfg = {
    "train_batch_size": 64,
    "train_micro_batch_size_per_gpu": 16,
    "gradient_accumulation_steps": 2,
    "bf16": {"enabled": True},
    "optimizer": {
        "type": "AdamW",
        "params": {"lr": 2e-4, "betas": [0.9, 0.999], "eps": 1e-8, "weight_decay": 0.01},
    },
    "zero_optimization": {
        "stage": 2,
        "allgather_partitions": True,
        "allgather_bucket_size": 2e8,
        "overlap_comm": True,
        "reduce_scatter": True,
        "reduce_bucket_size": 2e8,
        "contiguous_gradients": True,
    },
}

distributor = DeepspeedTorchDistributor(
    numGpus=2,
    nnodes=1,
    localMode=False,
    useGpu=True,
    deepspeedConfig=zero2_cfg,
)
```

---

## 6. Auto-Expiring `3.0-ml-ubuntu24` GCE L4 Cluster Lifecycle & `RayDP`

### 6.1 Ephemeral Cluster Specification (`build_gce_gpu_cluster_spec`)

Every GCE GPU cluster provisioned in this lesson enforces four zero-waste and zero-trust controls via `spark_ml_lab.batches`:

1. **Image Version (`3.0-ml-ubuntu24`)**: Pre-installs Ubuntu 24.04 LTS (`cgroups v2`), NVIDIA L4 drivers, CUDA 12.x, PyTorch, DeepSpeed, and Spark 3.5/4.x YARN GPU resource discovery.
2. **Internal-IP-Only Networking (`internal_ip_only=True` / `--no-address`)**: Strips external public IPv4 addresses from all master and worker VMs, routing GCS/BigQuery/Artifact Registry traffic over Private Google Access.
3. **Idle Auto-Expiration (`max_idle_seconds=1800` / `--max-idle=30m`)**: Automatically deletes the cluster after 30 minutes of job inactivity (`idleDeleteTtl: "1800s"`) alongside a hard ceiling (`autoDeleteTtl: "7200s"`).
4. **Deterministic `try / finally` Teardown (`ensure_gce_gpu_cluster` -> `delete_gce_gpu_cluster`)**: When `ensure_gce_gpu_cluster` creates a fresh cluster (`teardown_owner(status) == True`), the `finally:` block immediately calls `delete_gce_gpu_cluster(cluster_name, cfg)` upon script completion or exception.

### 6.2 Ray-on-Spark (`RayDP` / `raydp`) Zero-Copy Actor Mesh

When orchestrating hybrid preprocessing + distributed PyTorch/DeepSpeed training with **`RayDP` (`raydp`)**, Ray workers co-locate inside YARN executor containers and exchange Apache Arrow record batches through the Linux `/dev/shm` shared-memory Plasma object store (`spark.executorEnv.RAY_OBJECT_STORE_ALLOW_SLOW_STORAGE=0`), avoiding GCS intermediate serialization bottlenecks.

---

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 8-stage notebook with executed outputs (`idx >= 2`), ZeRO-1/2/3 VRAM math, `DeepspeedTorchDistributor`, `3.0-ml-ubuntu24` spec inspection, `RayDP` config, and Stage 5 Break-It diagnostics | Open in Colab / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](./demo.py) | Standalone cloud-first CLI demo (`--dry-run` / `SPARK_ML_DRY_RUN=1` compatible) with `try / finally` `delete_gce_gpu_cluster` teardown | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.2_multinode_deepspeed_and_ray_on_spark/demo.py --dry-run` |
| [`exercise.py`](./exercise.py) | Guided coding exercise stub (`NotImplementedError` checkpoints) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.2_multinode_deepspeed_and_ray_on_spark/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution for the Lesson 05.2 exercise | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.2_multinode_deepspeed_and_ray_on_spark/solution.py --dry-run` |

---

## 8. Official Apache Spark ML Documentation Reference

| Topic | Official Apache Spark Documentation URL |
| :--- | :--- |
| **`DeepspeedTorchDistributor` Python API Reference** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.deepspeed.deepspeed_distributor.DeepspeedTorchDistributor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.deepspeed.deepspeed_distributor.DeepspeedTorchDistributor.html) |

### Companion Repository References
- **Module 05 Overview**: [`../README.md`](../README.md)
- **Lecture 05**: [`../../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md`](../../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md)
- **Architecture 05**: [`../../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md`](../../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- **Cheatsheet 04**: [`../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
