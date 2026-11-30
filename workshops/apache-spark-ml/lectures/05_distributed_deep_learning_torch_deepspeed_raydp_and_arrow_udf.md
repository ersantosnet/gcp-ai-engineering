# Module 05 Textbook Chapter — Distributed Deep Learning on Spark 4.2: `TorchDistributor`, DeepSpeed ZeRO-2, Ray-on-Spark (`raydp`), and Zero-Copy Arrow Batch Inference

> **Module**: `05_distributed_deep_learning_and_batch_inference` | **Lessons**: `01_torch_distributor_and_deepspeed` and `02_ray_on_spark_and_predict_batch_udf` | **Target Runtimes**: Google Cloud Serverless for Apache Spark (`2.3-ml` / Spark `4.x`) and Auto-Expiring Dataproc GCE `3.0-ml-ubuntu24` (`g2-standard-8` NVIDIA L4 GPU)

## 1. Learning Objectives & Architectural Overview

Modern tabular, sequence, and multimodal representation models require deep learning training and high-throughput batch scoring directly over multi-terabyte Lakehouse tables without exporting intermediate Parquet extracts to detached training clusters. When data engineers copy data out of Apache Iceberg into separate storage buckets for PyTorch training, they introduce dual-storage costs, stale data copies, and broken lineage governance. Apache Spark 4.2 unifies distributed deep learning and vectorized inference inside the same execution graph through four complementary subsystems:

1. **`pyspark.ml.torch.distributor.TorchDistributor` & Gang-Scheduled Barrier Execution**: Launches coordinated PyTorch DistributedDataParallel (`DDP`) worker processes across Spark executors using Spark's **barrier execution mode** (`RDDBarrier` / `mapInArrow(barrier=True)`) and the NVIDIA Collective Communications Library (`NCCL`) or `gloo` ring-allreduce backend.
2. **`DeepspeedTorchDistributor` & ZeRO Stage 1/2/3 Memory Sharding on `3.0-ml-ubuntu24` GPUs**: Partitions optimizer states ($P_{os}$), gradients ($P_g$), and model parameters ($P_p$) across data-parallel NVIDIA L4 GPUs on auto-expiring (`max-idle=30m`) Dataproc GCE clusters with YARN `cgroups` GPU device isolation.
3. **Ray-on-Spark (`raydp`) Unified Cluster Lifecycle**: Embeds an ephemeral Ray head and worker actor mesh directly inside Spark executors so Ray Tune hyperparameter search and Ray Train actors consume in-memory Spark DataFrames via Apache Arrow plasma/shared-memory buffers.
4. **Zero-Copy Arrow Batch Inference (`predict_batch_udf`) & Executor-Level `ModelCache`**: Streams Apache Arrow `RecordBatch` payloads directly into Contiguous NumPy / PyTorch tensor views (`make_predict_fn`), amortizing model weight deserialization once per executor Python worker process via a thread-safe singleton `ModelCache`.

```mermaid
flowchart TB
    subgraph Lakehouse["BigLake Iceberg Feature & Sequence Tables"]
        ICE["Iceberg Snapshot s_n<br/>Tabular + Sequence Tensors"]
    end
    subgraph Barrier["Spark 4.2 Barrier Stage & YARN cgroups GPU Isolation"]
        TD["TorchDistributor / DeepspeedTorchDistributor<br/>num_processes=2, use_gpu=True"]
        W0["Worker Rank 0 (GPU 0)<br/>cgroups Device Isolation<br/>ZeRO-2 Shard 0"]
        W1["Worker Rank 1 (GPU 1)<br/>cgroups Device Isolation<br/>ZeRO-2 Shard 1"]
        TD -->|"mapInArrow(barrier=True)"| W0
        TD -->|"mapInArrow(barrier=True)"| W1
        W0 <-->|"NCCL Ring-AllReduce<br/>2(N-1)/N Bandwidth Optimal"| W1
    end
    subgraph Inference["Vectorized Batch Scoring Stage"]
        CACHE["Executor Singleton ModelCache<br/>Load TorchScript / ONNX Once per PID"]
        UDF["predict_batch_udf (Arrow RecordBatch -> NumPy Batch)<br/>batch_size=2048 Zero-Copy Tensor Views"]
        CACHE --> UDF
    end
    ICE -->|"Arrow Stream"| TD
    W0 -->|"Save StateDict / TorchScript"| CACHE
    ICE -->|"Columnar Arrow Batches"| UDF
```

![TorchDistributor DeepSpeed & Arrow Batch Inference Throughput](../assets/05_torch_deepspeed_arrow_batch_throughput.png)

## 2. Conceptual Foundation & Distributed Systems Architecture

### 2.1 Why Standard Spark Map Tasks Fail for Synchronous Deep Learning

Standard Apache Spark stages follow an **embarrassingly parallel, lazy task scheduling model**: if a stage has $200$ partitions and the cluster has $16$ executor cores, the `TaskScheduler` launches $16$ tasks at a time, retries failed tasks independently, and streams results downstream.

Synchronous Stochastic Gradient Descent (`SGD` / `AdamW`) in PyTorch DistributedDataParallel (`DDP`), however, requires **gang scheduling**:
1. Every worker rank $r \in \lbrace 0, 1, \dots, N-1 \rbrace$ must be alive simultaneously before step $0$ begins so that `torch.distributed.init_process_group(backend="nccl")` can complete its TCP store rendezvous (`MASTER_ADDR`, `MASTER_PORT`, `WORLD_SIZE`, `RANK`).
2. After computing local backward gradients $\nabla L_r(\theta_t)$ on mini-batch $B_{r,t}$, all $N$ ranks must execute a collective `AllReduce` barrier before advancing to step $t+1$.
3. If even one rank crashes or gets preempted mid-epoch, the entire `NCCL` communicator aborts; restarting only the failed task while surviving ranks wait in a collective kernel deadlocks the job.

### 2.2 Spark Barrier Execution Mode (`barrier=True`) and `TorchDistributor`

Apache Spark resolves this mismatch with **Barrier Execution Mode** (`RDD.barrier()` and `DataFrame.mapInArrow(..., barrier=True)`):
- **All-or-Nothing Gang Scheduling**: The `DAGScheduler` verifies that at least $N$ free task slots exist simultaneously across the cluster before launching a barrier stage. If fewer than $N$ slots are available, the barrier stage waits in the scheduler queue rather than partially binding tasks.
- **Coordinated Fault Recovery**: If any task in a barrier stage fails, Spark immediately kills all $N$ sibling tasks in the barrier stage, resets the `NCCL` rendezvous state, and restarts all $N$ tasks together from the last persisted checkpoint.
- **`TaskContext.get().barrier()` & `allGather()`**: Inside the barrier task closure, rank $0$ binds an ephemeral rendezvous socket, calls `context.allGather(f"{host}:{port}")` so ranks $1 \dots N-1$ discover `MASTER_ADDR` and `MASTER_PORT`, and spawns the `torchrun` subprocesses with GPU environment variables (`CUDA_VISIBLE_DEVICES`) isolated per task.

### 2.3 YARN `cgroups` (`cgroups v2`) GPU Device Isolation on Dataproc GCE

When multiple GPU tasks run on a multi-GPU host (or when CPU preprocessing executors coexist with GPU training executors on a Dataproc `3.0-ml-ubuntu24` cluster), naive environment variable assignment (`CUDA_VISIBLE_DEVICES=0`) can be bypassed by child C++ libraries that query `nvml` / `/dev/nvidia*` directly.

Dataproc configures YARN `LinuxContainerExecutor` with **`cgroups`** (`cgroups v1` `devices` controller or `cgroups v2` eBPF device filter) and the YARN `gpu` resource plugin (`yarn.io/gpu`):
- When an executor requests `spark.executor.resource.gpu.amount=1`, YARN's `GpuResourceAllocator` assigns a physical minor device number (e.g., `/dev/nvidia0`) exclusively to that container's cgroup hierarchy.
- Any attempt by the process inside that cgroup to open `/dev/nvidia1` is blocked at the Linux kernel level with `EPERM`, preventing cross-task VRAM corruption or unintended GPU contention.
- Simultaneously, `cgroups` memory limits enforce `spark.executor.memoryOverhead` so pinned DMA host buffers (`pin_memory=True`) allocated by PyTorch `DataLoader` workers do not trigger kernel OOM kills outside YARN's accounting window.

### 2.4 Ray-on-Spark (`raydp`) vs. Native `TorchDistributor`

While `TorchDistributor` excels at homogeneous data-parallel (`DDP` / `FSDP` / DeepSpeed) training loops, complex reinforcement learning, asynchronous hyperparameter tuning (Ray Tune ASHA scheduler), or heterogeneous actor pipelines (e.g., 4 CPU data-augmentation actors feeding 2 GPU training actors) benefit from **Ray-on-Spark (`raydp`)**:
- `raydp.init_spark(app_name, num_executors, executor_cores, executor_memory)` starts a Ray cluster inside Spark executors using a background barrier job.
- `ray.data.from_spark(df)` streams Spark DataFrame partitions directly into the Ray Object Store (`/dev/shm` shared memory) in Apache Arrow format without writing temporary Parquet files to GCS.

### 2.5 Zero-Copy Arrow Batch Inference (`predict_batch_udf`) and `ModelCache`

Once a deep learning model is trained, scoring $10^8$ rows using a standard Python `@udf` incurs two catastrophic bottlenecks:
1. **Per-Row SerDe & Batch Size = 1**: Pickling one Python tuple at a time and invoking `model.forward(x_1)` leaves GPU Tensor Cores and CPU AVX-512 SIMD lanes over 95% idle.
2. **Repeated Model Weight Loading**: Loading a $500\text{ MB}$ TorchScript or ONNX checkpoint inside the UDF function body deserializes weights on every partition or batch.

`pyspark.ml.functions.predict_batch_udf` eliminates both bottlenecks:
- It takes a `make_predict_fn` factory that runs **once per Python worker process** (backed by a process-level `ModelCache` keyed by `(model_uri, device)`).
- Spark streams columnar Apache Arrow `RecordBatch` slices of size `batch_size` (e.g., `2048` rows) over the socket, converts numeric columns or fixed-length array columns into zero-copy 2-D/3-D NumPy arrays (`np.ndarray` of shape `(2048, D)`), calls the vectorized `predict_fn(batch_array)` inside `torch.inference_mode()`, and wraps the returned NumPy array directly back into an Arrow array.

## 3. Intuition & One Worked Example

Lessons `05.1` through `05.3` depend on three back-of-the-envelope sizing rules: **how much network traffic Ring-AllReduce sends per step**, **how many gigabytes of L4 GPU VRAM DeepSpeed ZeRO saves**, and **why caching + Arrow batching amortizes Python inference overhead**.

### 3.1 Ring-AllReduce Traffic Table & Batch Inference Amortization Intuitions
- **Ring-AllReduce traffic (`TorchDistributor`, `05.1`):** Instead of funnelling $N$ worker gradient copies into one bottleneck parameter server ($2(N - 1)B_{\text{grad}}$), `NCCL` arranges $N$ GPUs in a logical ring ($N - 1$ scatter-reduce hops + $N - 1$ all-gather hops over $1/N$-sized gradient slices). Each GPU sends less than $2\times$ the gradient tensor size **regardless of cluster width $N$**:
  $$V_{\text{per-GPU}}(N) = 2\left(\frac{N - 1}{N}\right) B_{\text{grad}}$$
  ```python
  ring_bytes_per_gpu = 2.0 * ((n_gpus - 1) / n_gpus) * grad_bytes  # 1.0x at N=2, 1.5x at N=4, 1.75x at N=8 (< 2.0x ceiling)
  ```
  - *Go deeper (including step-by-step chunk traces):* [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [LR schedules, batch size, and stability (`04/05`)](../../../learning/04-gradient-descent/05_lr_schedules_batch_size_and_stability.ipynb) · [Scale on GCP: distributed training (`06/08`)](../../../learning/06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb)

For a `25M`-parameter `FP32` model ($B_{\text{grad}} = 100\text{ MB}$) over a `12.5 GB/s` inter-GPU fabric:

| World Size ($N$ L4 GPUs) | Traffic Factor $2(N - 1) / N$ | Bytes Sent per GPU ($V_{\text{per-GPU}}$) | Ring Step Time at `12.5 GB/s` | Global Batch ($N \times 1{,}024$) |
| :---: | :---: | :---: | :---: | :---: |
| **`N = 2`** | `1.00x` | `100.0 MB` | `8.00 ms` | `2,048 rows/step` |
| **`N = 4`** | `1.50x` | `150.0 MB` | `12.00 ms` | `4,096 rows/step` |
| **`N = 8`** | `1.75x` | `175.0 MB` | `14.00 ms` | `8,192 rows/step` |

- **Batch inference & `ModelCache` startup amortization (`predict_batch_udf`, `05.3`):** Loading a `500 MB` checkpoint once per worker process via a singleton `ModelCache` divides load latency across all partitions processed by that PID, while vectorized Arrow batches (`batch_size=2048`) cut per-call Python/IPC dispatch overhead by $2{,}048\times$ compared to row-by-row `@udf` calls (`~70x` end-to-end partition speedup).
  ```python
  partition_ms = (load_ms / n_partitions) + math.ceil(n_rows / batch_size) * dispatch_ms + n_rows * simd_row_ms
  ```
  - *Go deeper:* [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Batching and KV cache management (`17/03`)](../../../learning/17-inference-optimization-and-serving/03_batching_and_kv_cache_management.ipynb) · [Serving economics simulator (`17/06`)](../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb)

### 3.2 Worked Example: DeepSpeed ZeRO Stage 1/2/3 VRAM Sharding (`05.2`)
Under mixed-precision (`BF16`) `AdamW`, a model with $\Psi$ parameters needs **$16\Psi$ bytes** of static model state (`2Ψ` BF16 weights + `2Ψ` BF16 gradients + `12Ψ` FP32 master weights, momentum $m_t$, and variance $v_t$). Standard `DDP` (`ZeRO-0`) replicates all $16\Psi$ bytes on every GPU, whereas DeepSpeed shards states across $N_{\text{GPU}}$ workers:

$$M_{\text{DDP}} = 16\Psi, \qquad M_{\text{ZeRO-1}} = \left(4 + \frac{12}{N_{\text{GPU}}}\right)\Psi, \qquad M_{\text{ZeRO-2}} = \left(2 + \frac{14}{N_{\text{GPU}}}\right)\Psi, \qquad M_{\text{ZeRO-3}} = \frac{16\Psi}{N_{\text{GPU}}}$$

```python
# Per-GPU static model-state VRAM in GB (psi_b = parameter count in billions, 1e9 bytes/GB)
ddp_gb   = 16.0 * psi_b
zero1_gb = (4.0 + 12.0 / n_gpus) * psi_b   # shards FP32 AdamW optimizer states (12 * psi_b)
zero2_gb = (2.0 + 14.0 / n_gpus) * psi_b   # shards BF16 gradients + AdamW states (14 * psi_b)
zero3_gb = (16.0 / n_gpus) * psi_b         # shards parameters + gradients + AdamW states
```

- **Why ZeRO-2 is the L4 sweet spot:** On a `1.5B`-parameter model across $N_{\text{GPU}} = 2$ NVIDIA L4 GPUs (`24 GB` VRAM each), standard `DDP` requires `24.00 GB` (`OOM` before activations!), while **ZeRO-2 drops static VRAM to `(2 + 14/2) * 1.5 = 13.50 GB/GPU`**, leaving `> 10 GB` for activations without ZeRO-3's extra per-layer parameter `AllGather` traffic.
- **Verified memory breakdown for $\Psi = 300\text{M}$ (`0.3B`) across $N_{\text{GPU}} = 4$ L4 GPUs:**
  - *Go deeper:* [Numerics and precision (`00/06`)](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Optimizer zoo (`04/04`)](../../../learning/04-gradient-descent/04_optimizer_zoo.ipynb) · [Quantization from scratch (`17/02`)](../../../learning/17-inference-optimization-and-serving/02_quantization_from_scratch.ipynb)

| Sharding Strategy ($\Psi = 0.3\text{B}, \thinspace N_{\text{GPU}} = 4$) | Parameter Memory ($2\Psi$, GB) | Gradient Memory ($2\Psi$, GB) | AdamW State Memory ($12\Psi$, GB) | Total Model-State VRAM per GPU (GB) |
| :--- | :---: | :---: | :---: | :---: |
| **ZeRO-0 (Standard PyTorch DDP)** | `0.60 GB` | `0.60 GB` | `3.60 GB` | `4.80 GB` ($1.00\times$ baseline) |
| **ZeRO-1 ($P_{os}$ Sharded)** | `0.60 GB` | `0.60 GB` | `0.90 GB` | `2.10 GB` ($2.29\times$ reduction) |
| **ZeRO-2 ($P_{os+g}$ Sharded)** | `0.60 GB` | `0.15 GB` | `0.90 GB` | **`1.65 GB`** (**$2.91\times$ reduction**) |
| **ZeRO-3 ($P_{os+g+p}$ Sharded)** | `0.15 GB` | `0.15 GB` | `0.90 GB` | `1.20 GB` ($4.00\times$ reduction) |

## 4. Distributed Engine Internals

### 4.1 PySpark 4.x `TorchDistributor` vs. `DeepspeedTorchDistributor` API & Default Traps

In Apache Spark 4.x, `TorchDistributor` and `DeepspeedTorchDistributor` live in **separate subpackages** and use different parameter naming conventions—and **both default to driver-local mode (`True`)** unless explicitly overridden for cluster barrier execution:

| Contract Dimension | `TorchDistributor` (`05.1` Serverless L4 GPU) | `DeepspeedTorchDistributor` (`05.2` GCE `3.0-ml-ubuntu24` L4 GPU) |
| :--- | :--- | :--- |
| **Import Path** | `from pyspark.ml.torch.distributor import TorchDistributor` | `from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor` |
| **Worker / GPU Count** | `num_processes=2` (`snake_case`) | `numGpus=2, nnodes=1` (**`camelCase`**) |
| **Cluster Barrier Flag** | `local_mode=False` (**default is `True`!**) | `localMode=False` (**`camelCase`; default is `True`!**) |
| **GPU Resource Flag** | `use_gpu=True` (`snake_case`) | `useGpu=True` (**`camelCase`**) |
| **GCP Provisioning Keys** | `dataproc.executor.compute.tier=premium`, `accelerator.type=l4`, `provisioning.mode=queue` (DWS `1800s`) | `g2-standard-8`, `--no-address`, `--max-idle=30m`, `spark.dynamicAllocation.enabled=false` |

### 4.2 Arrow `predict_batch_udf` Batching & Worker Singleton Reuse (`05.3`)

When Catalyst executes `predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=2048, input_tensor_shapes=[[16]])`:
1. **`ArrowEvalPythonExec` Slicing:** The JVM streams Arrow IPC batches (`spark.sql.execution.arrow.maxRecordsPerBatch`) to persistent Python worker processes (`spark.python.worker.reuse=true`), re-chunking rows into contiguous `float32` NumPy arrays of shape `(batch_size, 16)` before calling `predict_fn`.
2. **Process-Level `ModelCache` Lifetime:** Because `make_predict_fn()` runs once per Python worker initialization and `ExecutorModelCache` guards model deserialization with a `threading.Lock()`, subsequent Spark tasks scheduled onto the same executor reuse warm TorchScript/ONNX weights with zero disk or GCS reads.
3. **Strict Tensor Shape Validation:** Every row in `feature_array_16d` must match `input_tensor_shapes=[[16]]` (non-null, fixed length `16`) so PyArrow can construct a zero-copy 2-D buffer without falling back to ragged Python lists.

| Lesson Directory | Core PySpark 4.x & GPU Primitives | Verification Invariants |
| :--- | :--- | :--- |
| **`05.1_torch_distributor_ddp_on_serverless_gpus`** | `TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)`, `NCCL` Ring-AllReduce, Serverless L4 + DWS `queue` | Static allocation (`dynamicAllocation=false`); per-GPU ring volume matches $2(N-1)/N \cdot B_{\text{grad}}$. |
| **`05.2_multinode_deepspeed_and_ray_on_spark`** | `DeepspeedTorchDistributor(..., localMode=False, useGpu=True)`, ZeRO-2, `raydp` `/dev/shm` Arrow Plasma on `3.0-ml-ubuntu24` | ZeRO-2 cuts `1.5B` static VRAM to `13.50 GB/GPU` on `2x L4` (`1.65 GB/GPU` at `0.3B` on `4x L4`); `--max-idle=30m` enforced. |
| **`05.3_arrow_predict_batch_udf_and_model_cache`** | `predict_batch_udf(batch_size=2048, input_tensor_shapes=[[16]])`, thread-safe singleton `ModelCache`, `torch.inference_mode()` | Weights deserialize once per worker PID; ragged or null input arrays fail fast prior to Arrow tensor conversion. |

## 5. Production Code Blueprint & Execution Semantics

### 5.1 Distributed PyTorch Training via `TorchDistributor` and `DeepspeedTorchDistributor`

```python
import os
import tempfile
import torch
import torch.nn as nn
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, TensorDataset, DistributedSampler
from pyspark.ml.torch.distributor import TorchDistributor

class ResidualTabularEncoder(nn.Module):
    """Two-block residual MLP for tabular anomaly classification."""

    def __init__(self, in_features: int = 16, hidden_dim: int = 64) -> None:
        super().__init__()
        self.input_proj = nn.Linear(in_features, hidden_dim)
        self.block = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
        )
        self.head = nn.Linear(hidden_dim, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.input_proj(x)
        return self.head(h + self.block(h)).squeeze(-1)

def train_ddp_worker(learning_rate: float = 1e-3, epochs: int = 3) -> dict[str, float]:
    """Executed inside each gang-scheduled barrier worker via TorchDistributor."""
    use_cuda = torch.cuda.is_available()
    backend = "nccl" if use_cuda else "gloo"
    dist.init_process_group(backend=backend)

    rank = int(os.environ.get("RANK", "0"))
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    world_size = int(os.environ.get("WORLD_SIZE", "1"))
    device = torch.device(f"cuda:{local_rank}" if use_cuda else "cpu")

    torch.manual_seed(42)
    X_synthetic = torch.randn(4096, 16)
    y_synthetic = ((X_synthetic[:, 0] * X_synthetic[:, 1] + X_synthetic[:, 2]) > 0.25).float()
    dataset = TensorDataset(X_synthetic, y_synthetic)
    sampler = DistributedSampler(dataset, num_replicas=world_size, rank=rank, shuffle=True)
    loader = DataLoader(dataset, batch_size=128, sampler=sampler)

    model = ResidualTabularEncoder(in_features=16, hidden_dim=64).to(device)
    ddp_model = DDP(model, device_ids=[local_rank] if use_cuda else None)
    optimizer = torch.optim.AdamW(ddp_model.parameters(), lr=learning_rate, weight_decay=1e-4)
    criterion = nn.BCEWithLogitsLoss()

    final_loss = 0.0
    for epoch in range(epochs):
        sampler.set_epoch(epoch)
        epoch_loss = torch.zeros(1, device=device)
        steps = 0
        for batch_x, batch_y in loader:
            batch_x, batch_y = batch_x.to(device), batch_y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = ddp_model(batch_x)
            loss = criterion(logits, batch_y)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.detach()
            steps += 1
        dist.all_reduce(epoch_loss, op=dist.ReduceOp.AVG)
        final_loss = float(epoch_loss.item() / max(steps, 1))

    checkpoint_bytes = b""
    if rank == 0:
        scripted = torch.jit.script(ddp_model.module.cpu().eval())
        with tempfile.NamedTemporaryFile(suffix=".pt", delete=False) as tmp:
            scripted.save(tmp.name)
            tmp.seek(0)
            checkpoint_bytes = open(tmp.name, "rb").read()
            os.unlink(tmp.name)

    dist.destroy_process_group()
    return {"final_loss": round(final_loss, 5), "world_size": float(world_size), "ckpt_bytes": float(len(checkpoint_bytes))}

def run_torch_distributor_cluster_demo(num_gpus: int = 2) -> dict[str, float]:
    """Launches TorchDistributor across Spark barrier GPU executors (local_mode=False)."""
    distributor = TorchDistributor(
        num_processes=num_gpus,
        local_mode=False,
        use_gpu=True,
    )
    return distributor.run(train_ddp_worker, 1e-3, 3)
```

### 5.2 Zero-Copy Vectorized Batch Scoring via `predict_batch_udf` & Executor `ModelCache`

```python
import io
import threading
from typing import Callable
import numpy as np
import torch
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import FloatType
from pyspark.ml.functions import predict_batch_udf

class ExecutorModelCache:
    """Thread-safe process-level singleton cache for TorchScript / ONNX models on Spark executors."""

    _lock = threading.Lock()
    _models: dict[str, torch.jit.ScriptModule] = {}

    @classmethod
    def get_or_load(cls, cache_key: str, serialized_model_bytes: bytes) -> torch.jit.ScriptModule:
        if cache_key not in cls._models:
            with cls._lock:
                if cache_key not in cls._models:
                    buffer = io.BytesIO(serialized_model_bytes)
                    module = torch.jit.load(buffer, map_location="cpu")
                    module.eval()
                    cls._models[cache_key] = module
        return cls._models[cache_key]

def build_tabular_predict_batch_udf(serialized_model_bytes: bytes, batch_size: int = 2048):
    """Creates a zero-copy Arrow predict_batch_udf backed by ExecutorModelCache."""

    def make_predict_fn() -> Callable[[np.ndarray], np.ndarray]:
        model = ExecutorModelCache.get_or_load("residual_tabular_v1", serialized_model_bytes)

        def predict(inputs: np.ndarray) -> np.ndarray:
            # inputs has shape (batch_size, 16) transferred via zero-copy Arrow RecordBatch
            tensor_x = torch.as_tensor(inputs, dtype=torch.float32)
            with torch.inference_mode():
                logits = model(tensor_x)
                probs = torch.sigmoid(logits)
            return probs.numpy().astype(np.float32)

        return predict

    return predict_batch_udf(
        make_predict_fn=make_predict_fn,
        return_type=FloatType(),
        batch_size=batch_size,
        input_tensor_shapes=[[16]],
    )

def score_lakehouse_dataframe(df: DataFrame, serialized_model_bytes: bytes) -> DataFrame:
    """Applies vectorized Arrow batch inference over a 16-dimensional feature array column."""
    batch_infer_udf = build_tabular_predict_batch_udf(serialized_model_bytes, batch_size=2048)
    return df.withColumn("dl_anomaly_prob", batch_infer_udf(F.col("feature_array_16d")))
```

### 5.3 DeepSpeed ZeRO-2 Configuration & `DeepspeedTorchDistributor` Blueprint

When training models whose `AdamW` states exceed single-GPU L4 VRAM (`24 GB`), `DeepspeedTorchDistributor` wraps the training function or script with a DeepSpeed ZeRO-2 configuration dictionary:

```python
from typing import Any
from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor

def build_deepspeed_zero2_config(train_batch_size: int = 256, micro_batch_size: int = 64) -> dict[str, Any]:
    """Returns a production DeepSpeed ZeRO-2 configuration with BF16 and contiguous gradients."""
    return {
        "train_batch_size": train_batch_size,
        "train_micro_batch_size_per_gpu": micro_batch_size,
        "gradient_accumulation_steps": max(train_batch_size // (micro_batch_size * 2), 1),
        "bf16": {"enabled": True},
        "zero_optimization": {
            "stage": 2,
            "allgather_partitions": True,
            "allgather_bucket_size": 200000000,
            "overlap_comm": True,
            "reduce_scatter": True,
            "reduce_bucket_size": 200000000,
            "contiguous_gradients": True,
        },
        "optimizer": {
            "type": "AdamW",
            "params": {
                "lr": 3e-4,
                "betas": [0.9, 0.999],
                "eps": 1e-8,
                "weight_decay": 0.01,
            },
        },
    }

def create_deepspeed_distributor(num_gpus: int = 2, num_nodes: int = 1) -> DeepspeedTorchDistributor:
    """Instantiates DeepspeedTorchDistributor with Spark 4.x camelCase cluster barrier flags."""
    ds_config = build_deepspeed_zero2_config()
    return DeepspeedTorchDistributor(
        numGpus=num_gpus,
        nnodes=num_nodes,
        localMode=False,
        useGpu=True,
        deepspeedConfig=ds_config,
    )
```

### 5.4 Ray-on-Spark (`raydp`) Actor Mesh & Zero-Copy Arrow Bridge

When combining asynchronous hyperparameter search (Ray Tune) or multi-stage CPU feature augmentation actors with GPU training actors inside the same Spark job, `raydp` embeds a Ray cluster inside Spark executors and bridges DataFrames over shared-memory Arrow plasma buffers:

```python
from typing import Any
from pyspark.sql import DataFrame, SparkSession

def build_ray_on_spark_spec(
    num_executors: int = 2,
    executor_cores: int = 4,
    executor_memory: str = "16G",
) -> dict[str, Any]:
    """Builds the Ray-on-Spark (raydp) initialization and Arrow object store contract."""
    return {
        "app_name": "spark42-raydp-actor-mesh",
        "num_executors": num_executors,
        "executor_cores": executor_cores,
        "executor_memory": executor_memory,
        "ray_object_store_shm": "/dev/shm",
        "arrow_zero_copy": True,
        "barrier_gang_scheduled": True,
    }
```

## 6. Cloud Runtime Trade-Offs: Serverless vs. Dataproc GCE (`3.0-ml-ubuntu24`) & GKE

| Architectural Dimension | Serverless for Apache Spark (`2.3-ml` CPU) | Auto-Expiring Dataproc GCE (`3.0-ml-ubuntu24` + NVIDIA L4 GPU) | Dataproc on GKE (GPU Node Pools with Time-Sharing / MIG) |
| :--- | :--- | :--- | :--- |
| **Best-Fit Deep Learning Workload** | Small-to-medium embedding fine-tuning (`gloo` CPU DDP) and large-scale CPU AVX-512 `predict_batch_udf` scoring | Multi-GPU `TorchDistributor` (`NCCL`), `DeepspeedTorchDistributor` ZeRO-2, and GPU `predict_batch_udf` | Continuous multi-tenant inference & Ray-on-Spark (`raydp`) actor pools sharing GKE GPU node pools |
| **GPU & Collective Backend** | CPU-only (`gloo` collective backend over internal VPC TCP) | Dedicated NVIDIA L4 (`24 GB` VRAM) with CUDA, cuDNN, `NCCL` ring/tree collectives, and YARN `cgroups` isolation | Kubernetes device plugin (`nvidia.com/gpu`) with GKE Pod `cgroups v2` isolation |
| **Cost Governance & Auto-Expiration** | Auto-scales executors to zero upon batch completion; zero idle VM cost | Enforce `--max-idle=30m` (`1800s` TTL) + Spot/Preemptible non-barrier scoring workers ($\approx$ \$0.71/hr per `g2-standard-8`) | Relies on GKE Cluster Autoscaler / Node Auto-Provisioning scale-to-zero on GPU node pools |
| **Preemption Tolerance in Barrier Stages** | High availability managed by Serverless control plane | **Never use Spot VMs for `barrier=True` training workers** (a single preemption kills the entire barrier stage); use Standard On-Demand or DWS Flex-Start for barrier ranks | Configure GKE PriorityClasses so barrier training pods cannot be evicted by batch scoring pods |

### 6.1 Ephemeral GPU Cluster Provisioning Command (`3.0-ml-ubuntu24`)

When launching `DeepspeedTorchDistributor` on Google Cloud, always attach `--max-idle=30m` and enable YARN `cgroups` GPU isolation:

```bash
gcloud dataproc clusters create spark-dl-l4-ephemeral \
  --region=us-central1 \
  --image-version=3.0-ml-ubuntu24 \
  --master-machine-type=n2-standard-4 \
  --worker-machine-type=g2-standard-8 \
  --num-workers=2 \
  --max-idle=30m \
  --properties="spark:spark.executor.resource.gpu.amount=1,spark:spark.task.resource.gpu.amount=1,spark:spark.sql.execution.arrow.maxRecordsPerBatch=2048"
```

### 6.2 Executor Memory, `memoryOverhead`, and Pinned DMA Buffer Sizing Matrix

When running PyTorch `DataLoader(pin_memory=True, num_workers=2)` or `predict_batch_udf(batch_size=2048)` inside a YARN `cgroups` container, all PyTorch C++ `libtorch` tensors, CUDA context allocations ($\sim 800\text{ MB}$ host page table overhead), and Apache Arrow `RecordBatch` buffers reside in **off-heap native memory** (`spark.executor.memoryOverhead`), NOT the JVM heap (`spark.executor.memory`):

| Machine Type (`3.0-ml-ubuntu24`) | Physical Host RAM | JVM Heap (`spark.executor.memory`) | Native Off-Heap (`spark.executor.memoryOverhead`) | PyTorch / Arrow / CUDA Pinned DMA Budget |
| :--- | :---: | :---: | :---: | :--- |
| **`g2-standard-8` (1x L4 GPU, 8 vCPU)** | `32 GB` | `8 GB` | `18 GB` | `12 GB` `libtorch` + `4 GB` Arrow IPC + `2 GB` CUDA context |
| **`g2-standard-16` (1x L4 GPU, 16 vCPU)** | `64 GB` | `12 GB` | `42 GB` | `28 GB` `libtorch`/Ray `/dev/shm` + `10 GB` Arrow IPC + `4 GB` CUDA |
| **`g2-standard-24` (2x L4 GPU, 24 vCPU)** | `96 GB` | `16 GB` | `68 GB` | `48 GB` dual-rank ZeRO-2 CPU offload + `14 GB` Arrow + `6 GB` CUDA |

## 7. Failure Modes, Diagnostic Signals & FinOps Guardrails

### 7.1 Five High-Frequency Distributed Deep Learning Failure Modes

1. **Barrier Stage Starvation (`[BARRIER_EXECUTION_WAITING_FOR_SLOTS]` Indefinite Hang)**:
   - **Symptom**: `TorchDistributor(num_processes=4, local_mode=False, use_gpu=True)` logs `Waiting for 4 task slots to become available in barrier stage` indefinitely and never starts epoch 0.
   - **Root Cause**: Either `num_processes` exceeds total GPU task slots (`num_executors * (spark.executor.resource.gpu.amount / spark.task.resource.gpu.amount)`), or dynamic allocation (`spark.dynamicAllocation.enabled=true`) has not yet scaled up executors because barrier stages require all slots simultaneously.
   - **Remediation**: Disable dynamic allocation during barrier training stages or set `spark.dynamicAllocation.minExecutors >= num_processes`, and verify `spark.task.resource.gpu.amount = 1.0`.
2. **`NCCL` Watchdog Timeout (`ProcessGroupNCCL.cpp: WorkNCCL timed out after 600000 ms`)**:
   - **Symptom**: Training runs for several steps and then hangs until `TORCH_NCCL_HEARTBEAT_TIMEOUT_SEC` aborts the barrier stage.
   - **Root Cause**: Uneven partition counts across worker ranks! If Rank 0 receives $33$ mini-batches from its Iceberg data shard while Rank 1 receives $32$ mini-batches, Rank 0 enters the $33\text{rd}$ backward `AllReduce` while Rank 1 has already exited the training loop.
   - **Remediation**: Always enforce equal batch counts across ranks using `DistributedSampler(..., drop_last=True)` or balance shard sizes before calling `mapInArrow(barrier=True)`.
3. **Spot VM Preemption Cascading Abort in Barrier Mode**:
   - **Symptom**: A 2-hour DeepSpeed ZeRO-2 training job restarts from epoch 0 every 25 minutes when running on Spot GPU workers.
   - **Root Cause**: Spark barrier stages kill and restart *all* tasks whenever any single task is lost. Spot preemption rate scales linearly with cluster width $N$.
   - **Remediation**: Use Standard On-Demand `g2-standard-8` instances (with `--max-idle=30m`) for synchronous barrier training, and save model checkpoints to GCS (`gs://...`) at the end of every epoch so restarts resume from the latest epoch.
4. **Driver OOM When Returning Uncompressed Checkpoints from `TorchDistributor.run()`**:
   - **Symptom**: `TorchDistributor.run(train_fn)` throws `java.lang.OutOfMemoryError: Requested array size exceeds VM limit` when returning a multi-gigabyte model dictionary directly as the Python return value.
   - **Root Cause**: `TorchDistributor` pickles the return value of Rank 0 over a local loopback socket back to the PySpark driver process.
   - **Remediation**: For models $> 100\text{ MB}$, write the checkpoint directly from Rank 0 to a shared GCS URI (`gs://bucket/checkpoints/model.pt`) or Distributed File System path and return only the lightweight URI string and scalar validation metrics dictionary.
5. **Arrow Batch Shape Mismatch (`ValueError: expected input_tensor_shapes [[16]], got ragged array`)**:
   - **Symptom**: `predict_batch_udf` fails mid-stage on a tiny fraction of rows.
   - **Root Cause**: Null or variable-length arrays in the input Spark `ArrayType(FloatType())` column prevent Arrow from constructing a contiguous 2-D NumPy buffer of shape `(batch_size, 16)`.
   - **Remediation**: Enforce fixed vector length upstream (`F.size(col) == 16`) and coalesce null arrays to a zero vector before invoking `predict_batch_udf`.

## 8. Key Takeaways & Cross-Module Bridge

- **Gang Scheduling Requires Barrier Mode**: `TorchDistributor` and `DeepspeedTorchDistributor` rely on Spark barrier execution (`barrier=True`) and YARN `cgroups` device isolation so all $N$ GPU ranks rendezvous simultaneously and share `NCCL` ring-allreduce collectives without deadlocking or contending on the same physical GPU.
- **DeepSpeed ZeRO-2 Eliminates Optimizer State Redundancy**: Sharding the $12\Psi$ AdamW states and $2\Psi$ gradients across $N_{\text{GPU}}$ workers reduces per-GPU model-state VRAM from $16\Psi$ to $2\Psi + \frac{14\Psi}{N_{\text{GPU}}}$ ($2.91\times$ savings on $4$ GPUs) with zero additional parameter communication overhead compared to standard `DDP`.
- **Vectorized Arrow Batch Inference (`predict_batch_udf`) + `ModelCache` Is Mandatory at Scale**: Deserializing TorchScript/ONNX weights once per executor process and scoring `batch_size=2048` contiguous Arrow tensor views delivers $>15\times$ higher throughput than row-at-a-time Python UDFs.
- **Bridge to Module `06_multimodal_lakehouse_and_genai`**: Now that we can train custom deep neural networks and execute high-throughput batch tensor inference on Spark, Module `06_multimodal_lakehouse_and_genai` extends the Lakehouse into semi-structured JSON `VariantType` telemetry, Cloud DLP + Regional Model Armor zero-trust sanitization, `gemini-3.8-flash` / `gemini-embedding-2` multimodal RAG, and the quantitative 3-Engine Architecture Matrix comparing Managed Spark, BigQuery AI, and BigFrames.

## 9. Official Documentation & Further Reading

- [PyTorch `DistributedDataParallel` (`DDP`) Official API Reference](https://pytorch.org/docs/stable/generated/torch.nn.parallel.DistributedDataParallel.html)
- [Apache Spark Barrier Execution Mode & GPU Resource Scheduling Guide](https://spark.apache.org/docs/latest/configuration.html#scheduling)
- [PyTorch Distributed communication package (`torch.distributed` & `NCCL`)](https://pytorch.org/docs/stable/distributed.html)
- [DeepSpeed ZeRO (Zero Redundancy Optimizer) Technical Overview](https://www.deepspeed.ai/tutorials/zero/)
- [Google Cloud Dataproc GPU Clusters & YARN `cgroups` Isolation Documentation](https://cloud.google.com/dataproc/docs/concepts/compute/gpus)
- [Apache Arrow PySpark Columnar In-Memory Execution Guide](https://spark.apache.org/docs/latest/api/python/user_guide/sql/arrow_pandas.html)
