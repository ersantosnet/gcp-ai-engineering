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

## 3. Mathematical Formulation & Vectorized Complexity

### 3.1 Ring-AllReduce Bandwidth Optimality (`NCCL` / `gloo`)

Let $\Theta \in \mathbb{R}^{\Psi}$ denote the flattened parameter gradient vector of a neural network with $\Psi$ parameters ($4\Psi$ bytes in `FP32` or $2\Psi$ bytes in `BF16`), distributed across $N$ worker ranks in a logical ring topology $(0 \to 1 \to \dots \to N-1 \to 0)$.

Each rank partitions its gradient vector into $N$ equal chunks $C_0, C_1, \dots, C_{N-1}$, each of size $\frac{B_{\text{grad}}}{N}$ bytes. Ring-AllReduce executes in two phases:
1. **Scatter-Reduce ($N-1$ steps)**: In step $s \in \lbrace 0, \dots, N-2 \rbrace$, rank $r$ sends chunk $(r - s) \bmod N$ to rank $(r + 1) \bmod N$ and receives chunk $(r - s - 1) \bmod N$ from rank $(r - 1) \bmod N$, accumulating the partial sum in place. After $N-1$ steps, each rank holds the globally reduced sum for exactly one chunk of size $\frac{B_{\text{grad}}}{N}$.
2. **All-Gather ($N-1$ steps)**: Over another $N-1$ ring hops, each rank circulates its completed sum chunk around the ring without further addition until all $N$ ranks hold all $N$ reduced chunks.

Total bytes transmitted per rank across both phases is:

$$B_{\text{Ring-AllReduce}} = 2 (N - 1) \frac{B_{\text{grad}}}{N} = 2 \left(1 - \frac{1}{N}\right) B_{\text{grad}}$$

Assuming link bandwidth $\beta$ (bytes/sec) and per-hop network latency $\alpha$ (seconds), the communication time per training step is:

$$T_{\text{AllReduce}}(N, B_{\text{grad}}) = 2(N - 1)\alpha + 2\left(\frac{N - 1}{N}\right) \frac{B_{\text{grad}}}{\beta}$$

As $N \to \infty$, the bandwidth term converges to $\frac{2 B_{\text{grad}}}{\beta}$, which is **independent of the number of workers $N$** and proven bandwidth-optimal.

### 3.2 DeepSpeed ZeRO Stage 1, Stage 2, and Stage 3 VRAM Accounting

Consider mixed-precision (`BF16` / `FP16`) training with an `AdamW` optimizer on a model with $\Psi$ parameters. In standard `DDP` (ZeRO-0), every GPU stores an identical replica of:
- **Parameters (`BF16`)**: $2\Psi$ bytes.
- **Gradients (`BF16`)**: $2\Psi$ bytes.
- **AdamW Optimizer States (`FP32` master weights + `FP32` momentum $m_t$ + `FP32` variance $v_t$)**: $4\Psi + 4\Psi + 4\Psi = 12\Psi$ bytes.

Thus, baseline `DDP` model-state memory per GPU is:

$$M_{\text{DDP}}(\Psi) = 2\Psi + 2\Psi + 12\Psi = 16\Psi \text{ bytes}$$

DeepSpeed **Zero Redundancy Optimizer (ZeRO)** shards these states across $N_{\text{GPU}}$ data-parallel ranks:
- **ZeRO Stage 1 ($P_{os}$ — Optimizer State Partitioning)**: Shards the $12\Psi$ AdamW states across $N_{\text{GPU}}$ ranks while keeping parameters and gradients replicated:

$$M_{\text{ZeRO-1}}(\Psi, N_{\text{GPU}}) = 2\Psi + 2\Psi + \frac{12\Psi}{N_{\text{GPU}}}$$

- **ZeRO Stage 2 ($P_{os+g}$ — Optimizer + Gradient Partitioning)**: Shards both the $12\Psi$ optimizer states and the $2\Psi$ gradients across $N_{\text{GPU}}$ ranks (using `Reduce-Scatter` instead of `AllReduce` during the backward pass, and `AllGather` on updated parameters after the local AdamW step):

$$M_{\text{ZeRO-2}}(\Psi, N_{\text{GPU}}) = 2\Psi + \frac{2\Psi + 12\Psi}{N_{\text{GPU}}} = 2\Psi + \frac{14\Psi}{N_{\text{GPU}}}$$

- **ZeRO Stage 3 ($P_{os+g+p}$ — Full Parameter, Gradient, and Optimizer Partitioning)**: Shards all $16\Psi$ bytes across $N_{\text{GPU}}$ ranks, gathering layer parameters on-the-fly before each forward and backward submodule invocation:

$$M_{\text{ZeRO-3}}(\Psi, N_{\text{GPU}}) = \frac{2\Psi + 2\Psi + 12\Psi}{N_{\text{GPU}}} = \frac{16\Psi}{N_{\text{GPU}}}$$

### 3.3 Batch Inference Throughput & Amortization Law (`predict_batch_udf`)

Let $t_{\text{load}}$ be the one-time model checkpoint deserialization latency per executor process, $t_{\text{ipc}}(B)$ be the Arrow socket IPC overhead for a batch of $B$ rows, and $t_{\text{fwd}}(B) = t_{\text{launch}} + B \cdot \tau_{\text{simd}}$ be the forward-pass compute latency (where $t_{\text{launch}}$ is fixed kernel/interpreter dispatch latency and $\tau_{\text{simd}}$ is the per-row vectorized FLOP time). Across a partition of $M$ rows:

$$T_{\text{partition}}(M, B) = \frac{t_{\text{load}}}{K_{\text{partitions}}} + \left\lceil \frac{M}{B} \right\rceil \left( t_{\text{ipc}}(B) + t_{\text{launch}} \right) + M \cdot \tau_{\text{simd}}$$

Increasing $B$ from $1$ (row-at-a-time `@udf`) to $2048$ (`predict_batch_udf`) reduces the fixed dispatch term $\left\lceil \frac{M}{B} \right\rceil t_{\text{launch}}$ by $2048\times$ while `ModelCache` drives $\frac{t_{\text{load}}}{K_{\text{partitions}}} \to 0$ over subsequent partitions.

## 4. Hand-Worked 3x3 Numerical Walkthrough

### 4.1 3-Worker by 3-Chunk Ring-AllReduce & DeepSpeed ZeRO Memory Table

Consider a neural network with $\Psi = 3.0 \times 10^8$ parameters ($300\text{M}$ parameters) trained across $N_{\text{GPU}} = 3$ worker ranks (`Rank 0`, `Rank 1`, `Rank 2`).

First, let us trace the **Ring-AllReduce Scatter-Reduce** phase over $3$ gradient chunks $C_0, C_1, C_2$ (each of size $200\text{ MB}$ in `BF16`, since $2\Psi = 600\text{ MB}$ total gradients) with initial local gradient values $g^{(r)} = [C_0^{(r)}, C_1^{(r)}, C_2^{(r)}]$:
- `Rank 0`: $g^{(0)} = [1.0, \quad 2.0, \quad 3.0]$
- `Rank 1`: $g^{(1)} = [4.0, \quad 5.0, \quad 6.0]$
- `Rank 2`: $g^{(2)} = [7.0, \quad 8.0, \quad 9.0]$

At **Step 1 of Scatter-Reduce**, `Rank 0` sends $C_0^{(0)}=1.0$ to `Rank 1`, `Rank 1` sends $C_1^{(1)}=5.0$ to `Rank 2`, and `Rank 2` sends $C_2^{(2)}=9.0$ to `Rank 0`:
- `Rank 0` updates $C_2$: $3.0 + 9.0 = 12.0$
- `Rank 1` updates $C_0$: $4.0 + 1.0 = 5.0$
- `Rank 2` updates $C_1$: $8.0 + 5.0 = 13.0$

At **Step 2 of Scatter-Reduce**, `Rank 0` sends its updated $C_2=12.0$ to `Rank 1`, `Rank 1` sends its updated $C_0=5.0$ to `Rank 2`, and `Rank 2` sends its updated $C_1=13.0$ to `Rank 0`:
- `Rank 0` updates $C_1$: $2.0 + 13.0 = 15.0$ (Full sum of $C_1 = 2.0 + 5.0 + 8.0 = 15.0$, mean $= 5.0$)
- `Rank 1` updates $C_2$: $6.0 + 12.0 = 18.0$ (Full sum of $C_2 = 3.0 + 6.0 + 9.0 = 18.0$, mean $= 6.0$)
- `Rank 2` updates $C_0$: $7.0 + 5.0 = 12.0$ (Full sum of $C_0 = 1.0 + 4.0 + 7.0 = 12.0$, mean $= 4.0$)

Second, let us evaluate per-GPU model-state memory (in Gigabytes, $10^9\text{ bytes}$) for $\Psi = 3.0 \times 10^8$ parameters across $3$ configurations (**ZeRO-0 DDP**, **ZeRO-2**, and **ZeRO-3**) with $N_{\text{GPU}} = 4$ GPUs (`24 GB` NVIDIA L4 VRAM):
- **Parameters ($2\Psi$)**: $0.60\text{ GB}$ in DDP and ZeRO-2; $\frac{0.60}{4} = 0.15\text{ GB}$ in ZeRO-3.
- **Gradients ($2\Psi$)**: $0.60\text{ GB}$ in DDP; $\frac{0.60}{4} = 0.15\text{ GB}$ in ZeRO-2 and ZeRO-3.
- **AdamW Optimizer States ($12\Psi$)**: $3.60\text{ GB}$ in DDP; $\frac{3.60}{4} = 0.90\text{ GB}$ in ZeRO-2 and ZeRO-3.

The 3x3 memory breakdown table across the three tensor categories and three sharding strategies is:

| Sharding Strategy ($N_{\text{GPU}} = 4$) | Parameter Memory ($2\Psi$, GB) | Gradient Memory ($2\Psi$, GB) | AdamW State Memory ($12\Psi$, GB) | Total Model-State VRAM per GPU (GB) |
| :--- | :---: | :---: | :---: | :---: |
| **ZeRO-0 (Standard PyTorch DDP)** | `0.60 GB` | `0.60 GB` | `3.60 GB` | `4.80 GB` ($1.00\times$) |
| **ZeRO-2 ($P_{os+g}$ Sharded)** | `0.60 GB` | `0.15 GB` | `0.90 GB` | `1.65 GB` ($2.91\times$ reduction) |
| **ZeRO-3 ($P_{os+g+p}$ Sharded)** | `0.15 GB` | `0.15 GB` | `0.90 GB` | `1.20 GB` ($4.00\times$ reduction) |

### 4.2 3x3 Vectorized Batch Inference Amortization Walkthrough

Now let us evaluate Equation (3.3) for scoring $M = 65536$ rows per partition across $K_{\text{partitions}} = 16$ partitions on an executor worker process where:
- One-time checkpoint load latency: $t_{\text{load}} = 800\text{ ms}$.
- Fixed dispatch + IPC latency per batch call: $t_{\text{ipc}}(B) + t_{\text{launch}} = 0.40\text{ ms}$.
- Per-row vectorized forward compute time: $\tau_{\text{simd}} = 0.005\text{ ms/row}$ ($327.68\text{ ms}$ total pure compute per partition).

We compare three inference architectures:
1. **Naive Row `@udf` ($B = 1$, Reload on Every Partition)**:
   - Model load term: $800.00\text{ ms}$.
   - Dispatch + IPC term: $65536 \times 0.40\text{ ms} = 26214.40\text{ ms}$.
   - Forward SIMD compute term: $327.68\text{ ms}$.
   - Total partition latency: $800.00 + 26214.40 + 327.68 = 27342.08\text{ ms}$ ($2397\text{ rows/s}$).
2. **Naive Pandas UDF ($B = 128$, Reload on Every Partition)**:
   - Model load term: $800.00\text{ ms}$.
   - Dispatch + IPC term: $\frac{65536}{128} \times 0.40 = 512 \times 0.40\text{ ms} = 204.80\text{ ms}$.
   - Forward SIMD compute term: $327.68\text{ ms}$.
   - Total partition latency: $800.00 + 204.80 + 327.68 = 1332.48\text{ ms}$ ($49183\text{ rows/s}$).
3. **`predict_batch_udf` + `ExecutorModelCache` ($B = 2048$, Amortized Across $K = 16$ Partitions)**:
   - Amortized model load term: $\frac{800.00}{16} = 50.00\text{ ms}$.
   - Dispatch + IPC term: $\frac{65536}{2048} \times 0.40 = 32 \times 0.40\text{ ms} = 12.80\text{ ms}$.
   - Forward SIMD compute term: $327.68\text{ ms}$.
   - Total partition latency: $50.00 + 12.80 + 327.68 = 390.48\text{ ms}$ ($167834\text{ rows/s}$ — a **$70.0\times$ throughput gain** over row `@udf`).

| Inference Architecture | Amortized Load Time ($\frac{t_{\text{load}}}{K}$, ms) | Dispatch & Arrow IPC ($\lceil \frac{M}{B} \rceil (t_{\text{ipc}} + t_{\text{launch}})$, ms) | Pure Tensor Compute ($M \cdot \tau_{\text{simd}}$, ms) | Total Partition Time (ms) & Throughput |
| :--- | :---: | :---: | :---: | :---: |
| **1. Row `@udf` ($B=1$, No Cache)** | `800.00 ms` | `26214.40 ms` | `327.68 ms` | `27342.08 ms` (`2,397 rows/s`) |
| **2. Pandas UDF ($B=128$, No Cache)** | `800.00 ms` | `204.80 ms` | `327.68 ms` | `1332.48 ms` (`49,183 rows/s`) |
| **3. `predict_batch_udf` ($B=2048$ + `ModelCache`)** | `50.00 ms` | `12.80 ms` | `327.68 ms` | `390.48 ms` (`167,834 rows/s`) |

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
from pyspark.ml.torch.distributor import TorchDistributor, DeepspeedTorchDistributor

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

def run_torch_and_deepspeed_demo(use_gpu: bool = False) -> dict[str, float]:
    """Launches TorchDistributor over Spark barrier execution."""
    distributor = TorchDistributor(
        num_processes=2,
        local_mode=not use_gpu,
        use_gpu=use_gpu,
    )
    metrics = distributor.run(train_ddp_worker, 1e-3, 3)
    return metrics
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
from pyspark.ml.torch.distributor import DeepspeedTorchDistributor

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

def create_deepspeed_distributor(num_gpus: int = 2, use_local_mode: bool = False) -> DeepspeedTorchDistributor:
    """Instantiates DeepspeedTorchDistributor for gang-scheduled ZeRO-2 training."""
    ds_config = build_deepspeed_zero2_config()
    return DeepspeedTorchDistributor(
        numGpus=num_gpus,
        useMode="local" if use_local_mode else "distributed",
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
