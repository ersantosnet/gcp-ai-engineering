# Lesson 05.1 — Gang-Scheduled `TorchDistributor` PyTorch DDP on Serverless L4 GPUs

> **Lesson Scope:** **Module 05, Lesson `05.1`** · **Runtime:** Google Cloud Managed Service for Apache Spark `2.3` / `3.0` (Apache Spark `4.1.2` with NVIDIA L4 GPUs & Dynamic Workload Scheduler Flex Start) · **Core API:** [`pyspark.ml.torch.distributor.TorchDistributor`](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.torch.distributor.TorchDistributor.html) (`local_mode=False, use_gpu=True`) · **Catalog:** `project_lakehouse.spark_ml_workshop`

---

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. **Architect Gang-Scheduled Barrier Execution on Serverless L4 GPUs:** Configure `build_serverless_batch_spec(..., enable_l4_gpu=True, disable_dynamic_allocation=True, enable_dws_flex_start=True, dws_allocation_timeout="1800s")` so all $N$ NVIDIA L4 GPU workers launch simultaneously inside a Spark Barrier Stage (`RDDBarrier`).
2. **Enforce Remote `TorchDistributor(local_mode=False, use_gpu=True)` Execution:** Understand why `TorchDistributor` defaults to `local_mode=True` in OSS PySpark and why cloud-native training must explicitly pass `local_mode=False` and `use_gpu=True` to distribute PyTorch `DistributedDataParallel` (`DDP`) workers across Spark executors instead of crashing the driver.
3. **Derive NCCL Ring-AllReduce Bandwidth Scaling & Linear Learning-Rate Scaling:** Compute per-GPU communication volume $V(N) = 2\frac{N-1}{N}B_{\text{grad}}$ across the 2-phase Scatter-Reduce + AllGather ring and apply linear learning-rate warmup $\eta(N) = N \cdot \eta_{\text{base}}$ for effective global batch size $B_{\text{global}} = N \cdot B_{\text{local}}$.
4. **Diagnose & Remediate Barrier Deadlocks (`Break-It at Scale`):** Prevent `spark.dynamicAllocation.enabled=true` starvation, unequal mini-batch counts across ranks (`drop_last=True` in `DistributedSampler`), and unguarded rank-`0` checkpoint writes.

---

## 2. Gang-Scheduled `TorchDistributor` & NCCL Ring-AllReduce Architecture

```mermaid
flowchart LR
    subgraph Lakehouse["BigLake Iceberg Gold Features"]
        Ice["project_lakehouse.spark_ml_workshop.gold_trip_features<br/>(Parquet / Arrow Shards on GCS)"]
    end

    subgraph Driver["Managed Spark Driver (Coordinator)"]
        TD["TorchDistributor(num_processes=2,<br/>local_mode=False, use_gpu=True)"]
        Barrier["Spark Barrier Stage (RDDBarrier)<br/>spark.dynamicAllocation.enabled=false<br/>spark.task.resource.gpu.amount=1"]
    end

    subgraph L4Ring["Gang-Scheduled NVIDIA L4 GPU Workers (NCCL Ring-AllReduce)"]
        Rank0["Executor Rank 0 (cuda:0)<br/>MASTER_ADDR / MASTER_PORT<br/>PyTorch DDP + DistributedSampler(drop_last=True)"]
        Rank1["Executor Rank 1 (cuda:0)<br/>WORLD_SIZE=2, RANK=1<br/>PyTorch DDP + DistributedSampler(drop_last=True)"]
        Rank0 <-->|"Scatter-Reduce + AllGather<br/>2((N-1)/N) B_grad Bytes"| Rank1
    end

    subgraph Checkpoints["Cloud Storage Artifact Sink"]
        GCS["gs://my-project-id-spark-staging/models/l05_1_ddp/model_rank0.pt<br/>(Written Exclusively by RANK == 0)"]
    end

    Ice --> TD
    TD --> Barrier
    Barrier --> Rank0
    Barrier --> Rank1
    Rank0 --> GCS
```

---

## 3. Mathematical Formulation: Synchronous Data-Parallel SGD & NCCL Ring-AllReduce

### 3.1 Synchronous Distributed Data-Parallel (`DDP`) Gradient Averaging

Let $\theta_t \in \mathbb{R}^{\Psi}$ denote the neural network parameter vector at step $t$, and let $N$ (`WORLD_SIZE`) NVIDIA L4 GPU workers each draw a disjoint local mini-batch $\mathcal{B}_{t}^{(r)}$ of size $B_{\text{local}}$ ($r \in \lbrace 0, 1, \dots, N-1 \rbrace$). Each worker computes its local gradient via backward propagation:

$$g_{t}^{(r)} = \frac{1}{B_{\text{local}}} \sum_{(x_i, y_i) \in \mathcal{B}_{t}^{(r)}} \nabla_{\theta} \mathcal{L}\left(f(x_i; \theta_t), y_i\right)$$

Before the optimizer updates parameters, `torch.nn.parallel.DistributedDataParallel` overlaps backward pass computation with an asynchronous **NCCL Ring-AllReduce** across gradient buckets (`25 MB` default bucket size), producing the exact global mini-batch gradient across $B_{\text{global}} = N \cdot B_{\text{local}}$ samples on every rank:

$$\bar{g}_t = \frac{1}{N} \sum_{r=0}^{N-1} g_{t}^{(r)} = \frac{1}{N \cdot B_{\text{local}}} \sum_{r=0}^{N-1} \sum_{(x_i, y_i) \in \mathcal{B}_{t}^{(r)}} \nabla_{\theta} \mathcal{L}\left(f(x_i; \theta_t), y_i\right)$$

To maintain identical stochastic gradient variance scale as $N$ grows, the base learning rate $\eta_{\text{base}}$ scales linearly with world size ($\eta_{\text{eff}} = N \cdot \eta_{\text{base}}$) following a $W$-step linear warmup.

### 3.2 Ring-AllReduce Communication Complexity ($3 \times 3$ Worked Table)

In a naive Parameter Server topology, a central coordinator must receive $N-1$ gradient vectors and broadcast $N-1$ updated weight vectors, creating an $\mathcal{O}(N \cdot B_{\text{grad}})$ network bottleneck:

$$V_{\text{parameter-server}}(N) = 2(N - 1) B_{\text{grad}}$$

By contrast, NCCL Ring-AllReduce partitions a gradient tensor of $B_{\text{grad}} = 4\Psi$ bytes (`FP32`) into $N$ chunks of size $B_{\text{grad}}/N$ and executes $N-1$ **Scatter-Reduce** steps followed by $N-1$ **AllGather** steps around a logical ring of GPU executors. Each GPU sends and receives:

$$V_{\text{per-GPU}}(N) = 2 \frac{N - 1}{N} B_{\text{grad}} \xrightarrow{N \to \infty} 2 B_{\text{grad}} \quad (\mathcal{O}(1)\text{ in } N)$$

For a tabular residual network with $\Psi = 25{,}000{,}000$ `FP32` parameters ($B_{\text{grad}} = 100\text{ MB}$) over a $12.5\text{ GB/s}$ inter-node fabric:

| World Size ($N$ L4 GPUs) | Multiplier $2\frac{N-1}{N}$ | Bytes Sent per GPU ($V_{\text{per-GPU}}$) | Ring Latency ($V_{\text{per-GPU}} / 12.5\text{ GB/s}$) | Effective Global Batch ($B_{\text{global}} = N \cdot 1024$) |
| :---: | :---: | :---: | :---: | :---: |
| **$N = 2$** | $2 \times \frac{1}{2} = 1.00$ | $100.0\text{ MB}$ | $8.00\text{ ms}$ | $2{,}048\text{ rows/step}$ |
| **$N = 4$** | $2 \times \frac{3}{4} = 1.50$ | $150.0\text{ MB}$ | $12.00\text{ ms}$ | $4{,}096\text{ rows/step}$ |
| **$N = 8$** | $2 \times \frac{7}{8} = 1.75$ | $175.0\text{ MB}$ | $14.00\text{ ms}$ | $8{,}192\text{ rows/step}$ |

---

## 4. Cloud Runtime Configuration: Serverless L4 GPUs & DWS Flex Start

When submitting a distributed PyTorch DDP job via `spark_ml_lab.batches.build_serverless_batch_spec` or `submit_serverless_batch(..., enable_l4_gpu=True, enable_dws_flex_start=True)`, `spark_ml_lab` enforces the following mandatory properties:

| Spark / Dataproc Property | Required Value | Architectural Rationale |
| :--- | :--- | :--- |
| `spark.dynamicAllocation.enabled` | `"false"` | **Mandatory for Barrier Execution (`RDDBarrier`):** Dynamic allocation cannot scale executors up/down mid-ring without tearing down the NCCL communicator |
| `spark.dataproc.executor.compute.tier` | `"premium"` | Unlocks NVIDIA L4 GPU accelerator attachment on Managed Service for Apache Spark Serverless |
| `spark.dataproc.executor.resource.accelerator.type` | `"l4"` | Provisions `nvidia-l4` (`24 GB` GDDR6 VRAM, Ada Lovelace Tensor Cores) on each executor |
| `spark.executor.resource.gpu.amount` | `"1"` | Assigns 1 physical L4 GPU per Spark executor container |
| `spark.task.resource.gpu.amount` | `"1"` | Guarantees 1:1 exclusive GPU binding per barrier task slot (`RANK`) |
| `spark.dataproc.executor.provisioning.mode` | `"queue"` | Enables Dynamic Workload Scheduler (`DWS`) Flex Start queued GPU provisioning |
| `spark.dataproc.executor.provisioning.allocationTimeout` | `"1800s"` | Allows up to 30 minutes for atomic multi-GPU gang allocation during regional demand spikes |

---

## 5. PySpark 4.x `TorchDistributor` & DDP Worker Implementation Pattern

### 5.1 Driver-Side `TorchDistributor` Instantiation (`local_mode=False, use_gpu=True`)

On the Spark driver, `TorchDistributor` must always be instantiated with explicit `local_mode=False` and `use_gpu=True`:

```python
from pyspark.ml.torch.distributor import TorchDistributor

distributor = TorchDistributor(
    num_processes=2,
    local_mode=False,
    use_gpu=True,
)
```

### 5.2 Executor-Side PyTorch DDP Worker Contract (`RANK`, `WORLD_SIZE`, `LOCAL_RANK`)

When `TorchDistributor.run(train_fn, *args)` launches a Barrier stage across the L4 GPU executors, it populates the standard `torchrun` environment variables (`MASTER_ADDR`, `MASTER_PORT`, `WORLD_SIZE`, `RANK`, `LOCAL_RANK`) on every worker container before invoking `train_fn`:

```python
import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, DistributedSampler

def train_ddp_on_executor(epochs: int = 4, batch_size: int = 64, lr: float = 1e-3):
    dist.init_process_group(backend="nccl")
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    global_rank = dist.get_rank()
    world_size = dist.get_world_size()
    torch.cuda.set_device(local_rank)
    device = torch.device(f"cuda:{local_rank}")

    try:
        model = build_tabular_mlp(input_dim=8).to(device)
        ddp_model = DDP(model, device_ids=[local_rank], output_device=local_rank)
        sampler = DistributedSampler(
            dataset,
            num_replicas=world_size,
            rank=global_rank,
            shuffle=True,
            drop_last=True,  # Prevents tail-batch NCCL all_reduce hang!
        )
        loader = DataLoader(dataset, batch_size=batch_size, sampler=sampler, drop_last=True)
        optimizer = torch.optim.AdamW(ddp_model.parameters(), lr=lr * world_size)

        for epoch in range(epochs):
            sampler.set_epoch(epoch)
            for features, labels in loader:
                optimizer.zero_grad(set_to_none=True)
                loss = loss_fn(ddp_model(features.to(device)), labels.to(device))
                loss.backward()
                optimizer.step()

        dist.barrier()
        if global_rank == 0:
            save_checkpoint_to_gcs(ddp_model.module.state_dict())
    finally:
        dist.destroy_process_group()
```

---

## 6. Stage 5 Break-It at Scale: Three Production DDP Failure Modes

1. **Trap 1 — Leaving `TorchDistributor` at Default `local_mode=True`:**
   In PySpark 4.x, `TorchDistributor.__init__` defaults to `local_mode: bool = True`. If an engineer writes `TorchDistributor(num_processes=2)` without `local_mode=False`, PySpark spawns all `torchrun` subprocesses on the **Spark Driver node** rather than across executor L4 GPUs, causing immediate driver OOM or missing-GPU errors.
2. **Trap 2 — Enabling `spark.dynamicAllocation.enabled=true` on a Barrier Stage:**
   Spark's `BarrierTaskScheduler` requires all `num_processes` GPU task slots to exist concurrently before launching rank `0..N-1`. If dynamic allocation is enabled or `num_processes` exceeds allocated executor GPU slots, the barrier stage hangs until `spark.barrier.sync.timeout` expires.
3. **Trap 3 — Unequal Shard Counts Across Ranks (`drop_last=False`):**
   If rank `0` receives $105$ mini-batches and rank `1` receives $104$ mini-batches, rank `0` enters its $105\text{-th}$ backward pass `all_reduce` while rank `1` has already exited the epoch loop, hanging the entire job until `NCCL_TIMEOUT` (`1800s`). Always configure `DistributedSampler(..., drop_last=True)`.

---

## 7. Stage-by-Stage Notebook Walkthrough (`demo.ipynb`)

| Stage | Title | Key Invariant Verified |
| :---: | :--- | :--- |
| **Stage 1** | Cloud Pre-Flight & `TorchDistributor` Contract Imports | Imports `TorchDistributor` from `pyspark.ml.torch.distributor` and masks project ID |
| **Stage 2** | Gang-Scheduled Serverless L4 GPU Batch Specification | Enforces `spark.dynamicAllocation.enabled="false"`, `accelerator.type="l4"`, `gpu.amount="1"` |
| **Stage 3** | Cloud `TorchDistributor(local_mode=False, use_gpu=True)` & Ring-AllReduce Math | Instantiates `TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)` and computes $2\frac{N-1}{N}B_{\text{grad}}$ |
| **Stage 4** | PyTorch DDP Worker Function (`DistributedDataParallel` + `DistributedSampler`) | Runs multi-epoch synchronized gradient descent with `drop_last=True` |
| **Stage 5** | Break-It Diagnostic: Barrier Starvation & Dynamic Allocation Anti-Pattern | Catches `dynamic_allocation=True` and `num_processes > available_gpu_slots` via `validate_ddp_barrier_config` |
| **Stage 6** | Fix-It Validation: Balanced Gang-Scheduled L4 GPU Slots | Confirms `num_processes == available_gpu_slots == 2` with `local_mode=False, use_gpu=True` |
| **Stage 7** | Convergence Visualization Across DDP Epochs | Renders headless-safe validation loss bar chart via `plot_metric_comparison` |
| **Stage 8** | Lesson Summary & Cleanup | Summarizes the verified `TorchDistributor` Serverless L4 GPU contract |

---

## 8. Lesson 05.1 Artifact Index & Execution Commands

| Artifact | Purpose | Execution / Inspection Command |
| :--- | :--- | :--- |
| **[`demo.ipynb`](./demo.ipynb)** | 8-Stage interactive 5-runtime notebook with sanitized execution outputs | Open in Colab, Colab Enterprise, Vertex AI Workbench, or BigQuery Studio |
| **[`demo.py`](./demo.py)** | End-to-end CLI script building L4 GPU DDP batch spec, `TorchDistributor(local_mode=False, use_gpu=True)`, and barrier validation | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.1_torch_distributor_ddp_on_serverless_gpus/demo.py --dry-run` |
| **[`exercise.py`](./exercise.py)** | Student coding exercise stub (`<0.05s` startup, raises `NotImplementedError`) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.1_torch_distributor_ddp_on_serverless_gpus/exercise.py` |
| **[`solution.py`](./solution.py)** | Complete verified solution with Ring-AllReduce telemetry & chart generation | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.1_torch_distributor_ddp_on_serverless_gpus/solution.py --dry-run` |

---

## 9. Official Apache Spark 4.x & Google Cloud Documentation References

### Required Apache Spark 4.x PySpark ML Documentation (`1` Canonical URL)

| Topic | Official Apache Spark Documentation URL |
| :--- | :--- |
| **`pyspark.ml.torch.distributor.TorchDistributor` API Reference** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.torch.distributor.TorchDistributor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.torch.distributor.TorchDistributor.html) |

### Companion Google Cloud & Architecture References
- [Module 05 Overview (`05_distributed_deep_learning_and_inference/README.md`)](../README.md)
- [Lecture 05 — Distributed Deep Learning: `TorchDistributor` DDP, DeepSpeed ZeRO-2, `RayDP` & Arrow Batch Inference](../../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md)
- [Architecture 05 — Gang-Scheduled DDP (`TorchDistributor`), DeepSpeed ZeRO-2, `RayDP` & `ModelCache` Topology](../../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- [Cheatsheet 04 — L4 GPU `SparkXGBClassifier`, `TorchDistributor` DDP, DeepSpeed ZeRO-2 & `RayDP` Guide](../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
