# Module 05 — Distributed Deep Learning & Zero-Copy Arrow Batch Inference (`TorchDistributor` DDP, Multi-Node DeepSpeed ZeRO-2, `RayDP` & `predict_batch_udf` + `ModelCache`)

> **Module Scope:** **3 Cloud-Native GPU & Inference Lessons (`05.1`–`05.3`)** · **Runtimes:** Google Cloud Managed Service for Apache Spark `3.0` Serverless L4 GPUs (`05.1`, `05.3`) + Auto-Expiring Dataproc on Compute Engine `3.0-ml-ubuntu24` L4 GPU Clusters (`--max-idle=30m`, `--no-address` for `05.2`) · **Storage & Catalogs:** BigLake Iceberg REST Catalog (`project_lakehouse`, `public_lakehouse`) + Cloud Storage Checkpoints (`gs://my-project-id-spark-staging`) · **Zero Local JVM Fallback**

## 💡 Executive Overview

Scaling deep learning and neural batch scoring across lakehouse tables requires eliminating three classical distributed systems bottlenecks: **driver-side memory bottlenecks during dataset materialization, uncoordinated executor allocation during NCCL ring formation, and per-batch model weight deserialization overhead during Python UDF scoring**.

Module 05 bridges **Apache Spark 4.x (`4.1.2`) feature engineering on BigLake Iceberg** with **gang-scheduled multi-GPU PyTorch training and zero-copy Apache Arrow batch inference**:
1. **Lesson `05.1` (`05.1_torch_distributor_ddp_on_serverless_gpus`) — Gang-Scheduled `TorchDistributor` PyTorch DDP on Serverless L4 GPUs:** Orchestrates barrier execution (`RDDBarrier`) across fixed NVIDIA L4 GPU workers (`spark.dynamicAllocation.enabled=false`, `spark.task.resource.gpu.amount=1`) using `pyspark.ml.torch.distributor.TorchDistributor(num_processes=N, local_mode=False, use_gpu=True)` and NCCL Ring-AllReduce (`torch.distributed.init_process_group(backend="nccl")`).
2. **Lesson `05.2` (`05.2_multinode_deepspeed_and_ray_on_spark`) — Multi-Node DeepSpeed ZeRO-2 & Ray-on-Spark (`RayDP`) on Auto-Expiring `3.0-ml-ubuntu24` GCE L4 GPU Clusters:** Shards optimizer states and gradients across L4 GPUs via `pyspark.ml.deepspeed.deepspeed_distributor.DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True, deepspeedConfig=...)` and runs Ray-on-Spark (`RayDP` / `raydp`) over an ephemeral `g2-standard-8` (`3.0-ml-ubuntu24`, `--max-idle=30m`, `--no-address`) cluster with deterministic post-job teardown (`ensure_gce_gpu_cluster` & `delete_gce_gpu_cluster`).
3. **Lesson `05.3` (`05.3_arrow_predict_batch_udf_and_model_cache`) — Zero-Copy Apache Arrow `predict_batch_udf`, Executor `ModelCache` & `ImageSchema` Vision Tensors:** Eliminates per-row serialization and repeated checkpoint reloads by combining `pyspark.ml.functions.predict_batch_udf(..., return_type=..., batch_size=...)` with process-level singleton weight caching via `pyspark.ml.model_cache.ModelCache` (`uuid.UUID`, `spark.python.worker.reuse=true`) and binary image tensor decoding via `pyspark.ml.image.ImageSchema`.

## 🏗️ Distributed Deep Learning & Zero-Copy Arrow Inference Topology

```mermaid
flowchart TB
    subgraph LakehousePlane["BigLake Iceberg Feature & Vision Tensor Plane"]
        Gold["project_lakehouse.spark_ml_workshop.gold_trip_features<br/>& Vision Tensor Manifests (ImageSchema)"]
        Staging["gs://my-project-id-spark-staging/checkpoints<br/>(Distributed PyTorch & DeepSpeed Model Artifacts)"]
    end

    subgraph TrainingPlane["Gang-Scheduled Multi-GPU Training Plane (Lessons 05.1 & 05.2)"]
        DDP["05.1 Serverless L4 GPU Barrier Stage<br/>TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)<br/>spark.dynamicAllocation.enabled=false + NCCL Ring-AllReduce"]
        ZeRO["05.2 Ephemeral GCE L4 GPU Cluster (3.0-ml-ubuntu24, --max-idle=30m)<br/>DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True)<br/>ZeRO-2 Optimizer/Gradient Sharding + RayDP Actor Mesh"]
    end

    subgraph InferencePlane["Zero-Copy Arrow Batch Inference Plane (Lesson 05.3)"]
        Arrow["05.3 Zero-Copy Arrow RecordBatch Stream<br/>predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=1024)<br/>ModelCache.get(UUID) / ModelCache.add(UUID, fn) + spark.python.worker.reuse=true"]
        Preds["project_lakehouse.spark_ml_workshop.gold_dl_batch_predictions"]
    end

    Gold --> DDP
    Gold --> ZeRO
    DDP --> Staging
    ZeRO --> Staging
    Staging --> Arrow
    Gold --> Arrow
    Arrow --> Preds
```

## 📚 Module 05 Lesson Map (`05.1` – `05.3`)

| Lesson | Title | Primary Spark 4.x Deep Learning & Cloud GPU Capabilities | Cloud Run Mode |
| :--- | :--- | :--- | :--- |
| **[`05.1`](./05.1_torch_distributor_ddp_on_serverless_gpus/README.md)** | **Gang-Scheduled `TorchDistributor` PyTorch DDP on Serverless L4 GPUs** | `pyspark.ml.torch.distributor.TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)`, Spark Barrier Execution Mode (`RDDBarrier`), `spark.dynamicAllocation.enabled=false`, `spark.dataproc.executor.resource.accelerator.type=l4`, DWS Flex Start (`allocationTimeout=1800s`), and NCCL Ring-AllReduce | Serverless L4 GPU Batch & Session (`runtime_version="3.0"`) |
| **[`05.2`](./05.2_multinode_deepspeed_and_ray_on_spark/README.md)** | **Multi-Node DeepSpeed ZeRO-2 & Ray-on-Spark (`RayDP`) on Ephemeral L4 GPU Clusters** | `pyspark.ml.deepspeed.deepspeed_distributor.DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True, deepspeedConfig=...)`, ZeRO Stage 2 VRAM partitioning, `RayDP` (`raydp`) actor mesh over Arrow `/dev/shm`, and auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU clusters (`ensure_gce_gpu_cluster` & `delete_gce_gpu_cluster`) | Ephemeral GCE L4 GPU Cluster (`3.0-ml-ubuntu24`, `--max-idle=30m`, `--no-address`) |
| **[`05.3`](./05.3_arrow_predict_batch_udf_and_model_cache/README.md)** | **Zero-Copy Arrow `predict_batch_udf`, Executor `ModelCache` & `ImageSchema` Inference** | `pyspark.ml.functions.predict_batch_udf(..., return_type=..., batch_size=..., input_tensor_shapes=...)`, `pyspark.ml.model_cache.ModelCache` keyed by `uuid.UUID`, `spark.python.worker.reuse=true`, and `pyspark.ml.image.ImageSchema` / `_ImageSchema` vision tensor pipelines | Interactive Serverless Session (`runtime_version="3.0"`) |

### Direct Artifact Index

| Lesson | Lesson Guide | Interactive Notebook | CLI Demo | Exercise Stub | Verified Solution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`05.1`** | [`README.md`](./05.1_torch_distributor_ddp_on_serverless_gpus/README.md) | [`demo.ipynb`](./05.1_torch_distributor_ddp_on_serverless_gpus/demo.ipynb) | [`demo.py`](./05.1_torch_distributor_ddp_on_serverless_gpus/demo.py) | [`exercise.py`](./05.1_torch_distributor_ddp_on_serverless_gpus/exercise.py) | [`solution.py`](./05.1_torch_distributor_ddp_on_serverless_gpus/solution.py) |
| **`05.2`** | [`README.md`](./05.2_multinode_deepspeed_and_ray_on_spark/README.md) | [`demo.ipynb`](./05.2_multinode_deepspeed_and_ray_on_spark/demo.ipynb) | [`demo.py`](./05.2_multinode_deepspeed_and_ray_on_spark/demo.py) | [`exercise.py`](./05.2_multinode_deepspeed_and_ray_on_spark/exercise.py) | [`solution.py`](./05.2_multinode_deepspeed_and_ray_on_spark/solution.py) |
| **`05.3`** | [`README.md`](./05.3_arrow_predict_batch_udf_and_model_cache/README.md) | [`demo.ipynb`](./05.3_arrow_predict_batch_udf_and_model_cache/demo.ipynb) | [`demo.py`](./05.3_arrow_predict_batch_udf_and_model_cache/demo.py) | [`exercise.py`](./05.3_arrow_predict_batch_udf_and_model_cache/exercise.py) | [`solution.py`](./05.3_arrow_predict_batch_udf_and_model_cache/solution.py) |

## 🧮 Mathematical & Systems Invariants Enforced in Module 05

1. **NCCL Ring-AllReduce Bandwidth Optimality (`05.1`):**
   Across $N$ gang-scheduled L4 GPU workers synchronizing a gradient tensor of $B_{\text{grad}}$ bytes via 2-phase Scatter-Reduce + AllGather ($2(N-1)$ ring steps of size $B_{\text{grad}}/N$), total bytes transmitted per GPU is independent of cluster size $N$ as $N \to \infty$:
   $$V_{\text{Ring-AllReduce}}(N) = 2 \frac{N - 1}{N} B_{\text{grad}} < 2 B_{\text{grad}}$$
   Barrier execution requires a fixed world size $N$, making `spark.dynamicAllocation.enabled = "false"` and `local_mode = False` mandatory invariants.
2. **DeepSpeed ZeRO-2 Mixed-Precision VRAM Partitioning (`05.2`):**
   For a model with $\Psi$ parameters trained in mixed precision (`FP16`/`BF16` weights + gradients of $2\Psi + 2\Psi$ bytes, plus `FP32` master weights, momentum, and variance of $4\Psi + 4\Psi + 4\Psi = 12\Psi$ bytes), standard DDP replicates all $16\Psi$ bytes on every GPU. DeepSpeed ZeRO Stage 2 shards optimizer states ($12\Psi$) and gradients ($2\Psi$) across $N_{\text{GPU}}$ workers:
   $$M_{\text{ZeRO-2}}(\Psi, N_{\text{GPU}}) = 2\Psi + \frac{2\Psi + 12\Psi}{N_{\text{GPU}}} = \left(2 + \frac{14}{N_{\text{GPU}}}\right)\Psi \text{ bytes}$$
3. **Zero-Copy Arrow Batch Inference & `ModelCache` Amortization (`05.3`):**
   Given model checkpoint load latency $T_{\text{load}}$, per-batch inference overhead $T_{\text{fixed}}$, per-row GPU/SIMD forward pass cost $c_{\text{infer}}$, batch size $B$, and $M$ total rows per executor worker:
   $$\text{Latency}_{\text{uncached}}(M, B) = \frac{M}{B}\left(T_{\text{load}} + T_{\text{fixed}}\right) + M c_{\text{infer}} \quad \longrightarrow \quad \text{Latency}_{\text{ModelCache}}(M, B) = T_{\text{load}} + \frac{M}{B}T_{\text{fixed}} + M c_{\text{infer}}$$
   Combining `ModelCache.add(uuid, predict_fn)` (`spark.python.worker.reuse=true`) with `predict_batch_udf(..., batch_size=B)` reduces checkpoint loading from $O(M/B)$ to $O(1)$ per persistent Python worker.

## 🛡️ Module 05 Cloud GPU, Deep Learning & FinOps Governance Gates

| Governance Gate | Target Runtime / API | Primary Mechanism | Production Failure Prevented |
| :--- | :--- | :--- | :--- |
| **`G-05.1a` Barrier Gang Scheduling** | Serverless L4 GPU Batch (`3.0`) | `spark.dynamicAllocation.enabled=false`, `spark.task.resource.gpu.amount=1`, `dws_allocation_timeout="1800s"` | Barrier stage starvation and `NCCL_TIMEOUT` hang from missing GPU slots |
| **`G-05.1b` Remote `TorchDistributor`** | `pyspark.ml.torch.distributor` | `TorchDistributor(num_processes=N, local_mode=False, use_gpu=True)` | Driver OOM from accidental `local_mode=True` single-node training |
| **`G-05.2a` `3.0-ml-ubuntu24` cgroups v2** | GCE L4 GPU Cluster (`g2-standard-8`) | `image_version="3.0-ml-ubuntu24"`, `internal_ip_only=True` (`--no-address`), `max_idle_seconds=1800` (`--max-idle=30m`) | Linux YARN `cgroups v2` hiding `/dev/nvidia*` devices on non-`-ml` images & runaway idle GPU billing |
| **`G-05.2b` CamelCase DeepSpeed Contract** | `pyspark.ml.deepspeed.deepspeed_distributor` | `DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True, deepspeedConfig=...)` | `ImportError` (wrong submodule) and `TypeError` (snake_case `local_mode` rejected) |
| **`G-05.2c` Deterministic Cluster Teardown** | `spark_ml_lab.batches` & `ledger` | `ensure_gce_gpu_cluster` paired with `delete_gce_gpu_cluster` & `teardown_owner` in `finally:` | Orphaned `g2-standard-8` L4 GPU clusters accruing post-lesson charges |
| **`G-05.3a` Keyword-Only `predict_batch_udf`** | `pyspark.ml.functions.predict_batch_udf` | `predict_batch_udf(make_fn, return_type=..., batch_size=..., input_tensor_shapes=...)` | `TypeError` from positional arguments or ragged tensor shape mismatches |
| **`G-05.3b` Process Singleton `ModelCache`** | `pyspark.ml.model_cache.ModelCache` | `ModelCache.get(UUID)` / `ModelCache.add(UUID, fn)` + `spark.python.worker.reuse=true` | Per-batch disk/GCS weight deserialization thrashing and executor OOM |

## 🚀 Quickstart & Verification Commands

```bash
# 1. Run Lesson 05.1 TorchDistributor DDP on Serverless L4 GPU demo
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.1_torch_distributor_ddp_on_serverless_gpus/demo.py --dry-run

# 2. Run Lesson 05.2 Multi-Node DeepSpeed ZeRO-2 & RayDP on 3.0-ml-ubuntu24 L4 GPU cluster demo
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.2_multinode_deepspeed_and_ray_on_spark/demo.py --dry-run

# 3. Run Lesson 05.3 Zero-Copy Arrow predict_batch_udf, ModelCache & ImageSchema demo
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.3_arrow_predict_batch_udf_and_model_cache/demo.py --dry-run

# 4. Validate notebooks, Markdown, links, retired models, and Ruff across Module 05
python3 tools/check_notebooks.py --require-executed \
  workshops/apache-spark-ml/05_distributed_deep_learning_and_inference
python3 tools/check_markdown.py workshops/apache-spark-ml/05_distributed_deep_learning_and_inference
python3 tools/check_links.py workshops/apache-spark-ml/05_distributed_deep_learning_and_inference
python3 tools/check_retired_models.py workshops/apache-spark-ml/05_distributed_deep_learning_and_inference
workshops/apache-spark-ml/.venv/bin/ruff check workshops/apache-spark-ml/05_distributed_deep_learning_and_inference
```

### Companion Reference Hub Files

- **Textbook Chapter:** [`lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md`](../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md)
- **Architecture Blueprint:** [`architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md`](../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- **GPU & Deep Learning Cheatsheet:** [`cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
- **Slide Deck:** [`slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md`](../slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md)
