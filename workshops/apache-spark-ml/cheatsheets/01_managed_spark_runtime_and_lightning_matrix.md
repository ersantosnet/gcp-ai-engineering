# Cheatsheet 01: Google Cloud Managed Spark Runtime & Lightning Engine Decision Matrix

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 03](../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md)

## 1. Managed Service for Apache Spark Runtime Version Matrix

Select the exact Google Cloud Managed Spark runtime version and execution tier based on your workload's API surface, native C++ vectorization needs, and GPU hardware requirements:

| Runtime Tier & Identifier | Apache Spark Version | Python / Java / CUDA Stack | Lightning Engine (Native C++ Gluten + Velox) | GPU / Hardware Support | Primary Workshop Modules & Workloads |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Serverless Runtime `3.0` (Default)** | **Spark `4.1.2`** | Python `3.12`, JDK `17` | Managed JVM + Catalyst + AQE optimizations | CPU Serverless + Ephemeral **NVIDIA L4 GPUs** (`SparkXGBClassifier`, `TorchDistributor`) | Modules `00`, `01`, `02`, `04`, `05.1`, `05.3`, `06`, `07` (`VariantType`, `transformWithState`, `@try_remote_fit`) |
| **Serverless Runtime `2.3` Premium** | **Spark `3.5.x`** | Python `3.11`, JDK `17` | **Native C++ Velox Engine** (`tier="premium"`, `spark.dataproc.lightningEngine.runtime=native`) | CPU Serverless + C4A Axion / x86 SIMD (`AVX-512` / `ARM Neon`) | Module `03` (`03.1`, `03.2`: high-volume Iceberg scans, skewed hash joins, window aggregations) |
| **Dataproc GCE `3.0-ml-ubuntu24`** | **Spark `4.1.2`** | Python `3.12`, PyTorch `2.5+`, DeepSpeed `0.17.2+`, CUDA `12.x` | Supported on Enterprise GCE (`3.0.2+`) | **`g2-standard-*` NVIDIA L4 GPUs** (`24 GB` VRAM) + YARN `cgroups v2` | Module `05.2` (`DeepspeedTorchDistributor` ZeRO-2 + `RayDP` with `--max-idle=30m` & `--no-address`) |
| **Dataproc GCE `c4a-standard-*` (Axion ARM)** | **Spark `3.5.x` / `4.1.2`** | ARM64 (`aarch64`) Ubuntu/Rocky, JDK `17` | Native ARM Neon SIMD with Lightning Engine | Google Axion custom ARM64 Neoverse V2 CPUs | Module `03.3` (CPU-intensive batch feature engineering at 30–45% better price-performance) |

## 2. Spark Connect Interactive Session vs. Serverless Batch Decision Matrix

```mermaid
flowchart LR
    W["Incoming PySpark ML / GenAI Workload"] --> Q1{"Requires legacy RDD<br/>spark.sparkContext?"}
    Q1 -->|"Yes (04.4 mllib)"| B1["Dataproc Serverless Batch<br/>(submit_serverless_batch)"]
    Q1 -->|"No (DataFrame / pyspark.ml)"| Q2{"Multi-GPU DeepSpeed ZeRO-2<br/>or Ray-on-Spark (05.2)?"}
    Q2 -->|"Yes"| B2["Auto-Expiring 3.0-ml-ubuntu24<br/>GCE L4 GPU Cluster (--max-idle=30m)"]
    Q2 -->|"No"| Q3{"Interactive Notebook / Ad-Hoc<br/>Exploration or KFP v2 Step?"}
    Q3 -->|"Interactive Notebook"| B3["ManagedSparkSession (Spark Connect gRPC)<br/>Runtime 3.0 or 2.3 Premium (ttl=3600s)"]
    Q3 -->|"Scheduled KFP v2 / L4 GPU Batch"| B1
```

| Execution Dimension | `ManagedSparkSession` (Spark Connect gRPC) | Dataproc Serverless Batch (`batches.create`) | Auto-Expiring GCE L4 GPU Cluster (`3.0-ml-ubuntu24`) |
| :--- | :--- | :--- | :--- |
| **Client Protocol** | Bidirectional HTTP/2 gRPC (`ExecutePlanRequest` protobufs) | Asynchronous REST / gRPC Job Submission (`DataprocPySparkBatchOp`) | SSH / Dataproc Jobs API / Spark Connect on Master |
| **Driver Location** | Remote Managed Spark Serverless Control Plane | Ephemeral Serverless Batch Driver Container | Dedicated `g2-standard-8` Master VM on Custom PGA Subnet |
| **Supported ML APIs** | Public `pyspark.ml.*` (`@try_remote_fit`, `RemoteModelRef`), `predict_batch_udf` | Full `pyspark.ml.*` + `SparkXGBClassifier` + `TorchDistributor` + legacy `pyspark.mllib` RDDs | `DeepspeedTorchDistributor` ZeRO-2 + `raydp` + `TorchDistributor` |
| **Session Lifecycle & TTL** | Auto-terminates via `ttl="3600s"` (1 hour max) + `teardown_owner()` | Terminates immediately on script exit + DWS `allocationTimeout="1800s"` | Enforces `--max-idle=30m` (`1800s`) + immediate `delete_gce_gpu_cluster()` |

## 3. Copy-Pasteable `spark_ml_lab` Session & Batch Launch Recipes

### 3.1 Standard Spark 4.x (`3.0`) Interactive Spark Connect Session
```python
from spark_ml_lab.preflight import verify_gcp_preflight
from spark_ml_lab.sessions import get_spark_session

cfg = verify_gcp_preflight()
spark = get_spark_session(
    app_name="spark4-lakehouse-pipeline",
    runtime_version="3.0",
    enable_lightning_nqe=False,
    extra_conf={
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
    },
)
```

### 3.2 Managed Spark `2.3` Premium with Native C++ Lightning Engine (Gluten + Velox)
```python
from spark_ml_lab.sessions import get_spark_session

spark_nqe = get_spark_session(
    app_name="lightning-engine-velox-join",
    runtime_version="2.3",
    enable_lightning_nqe=True,  # Sets tier="premium" and spark.dataproc.lightningEngine.runtime="native"
    extra_conf={
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.sources.v2.bucketing.enabled": "true",
        "spark.sql.sources.v2.bucketing.pushPartValues.enabled": "true",
    },
)
```

### 3.3 Serverless L4 GPU Batch Submission (`SparkXGBClassifier` / `TorchDistributor`)
```python
from spark_ml_lab.batches import submit_serverless_batch

batch_op = submit_serverless_batch(
    batch_id="spark-ml-l4-xgb-train-01",  # Lowercase alphanumeric + hyphens only!
    main_python_file_uri="gs://my-project-id-spark-staging/jobs/train_xgb_gpu.py",
    runtime_version="3.0",
    enable_l4_gpu=True,  # Enforces spark.dynamicAllocation.enabled=false + L4 accelerator
    owner_tag="m5_04_2",
)
```

## 4. Essential Spark Properties Reference Table

| Spark Property Key | Recommended Value | Architectural Purpose |
| :--- | :--- | :--- |
| `spark.dataproc.lightningEngine.runtime` | `native` | Activates Apache Gluten + Meta Velox C++ vectorized execution on `2.3` Premium |
| `spark.dataproc.driver.compute.tier` | `premium` | Required compute tier for Lightning Engine and GPU accelerators |
| `spark.dataproc.executor.compute.tier` | `premium` | Required executor tier for Lightning Engine and L4 GPU workers |
| `spark.dataproc.executor.resource.accelerator.type` | `l4` | Attaches NVIDIA L4 (`24 GB` VRAM) GPUs to Serverless Spark executors |
| `spark.dynamicAllocation.enabled` | `false` | **Mandatory (`false`)** for gang-scheduled `SparkXGBClassifier` and `TorchDistributor` |
| `spark.executor.resource.gpu.amount` | `1` | Allocates 1 physical L4 GPU per executor container |
| `spark.task.resource.gpu.amount` | `1.0` | Dedicates 1 full GPU per barrier training task (`SparkXGBClassifier` / `TorchDistributor`) |
| `spark.sql.execution.arrow.pyspark.enabled` | `true` | Enables zero-copy Apache Arrow serialization for `.toPandas()` and `predict_batch_udf` |
| `spark.sql.execution.arrow.maxRecordsPerBatch` | `4096` | Controls Arrow `RecordBatch` row count during vectorized UDF & client transfers |

## 5. `run-nqe-tool` Native Query Execution Qualification Checklist

1. **Export Spark Event Logs:** Configure `spark.eventLog.enabled=true` and `spark.eventLog.dir=gs://my-project-id-spark-staging/event-logs/`.
2. **Execute Qualification Analysis:** Run `run-nqe-tool` against the event log prefix to inspect per-stage Substrait operator support.
3. **Eliminate Fallback Blockers:**
   - Replace opaque Python `@udf` functions with native `pyspark.sql.functions`, `vector_to_array`, or SQL expressions (`F.expr(...)`).
   - Prefer `Parquet` / `Iceberg v2/v3` columnar scans over text/CSV inputs so Meta Velox reads dictionary-encoded vectors directly into off-heap Arrow buffers.

## 6. Runtime Selection Decision Checklist

| Engineering Scenario | Recommended Runtime & Tier | Mandatory Configuration Flags |
| :--- | :--- | :--- |
| **Interactive Lakehouse SQL & Feature Engineering (`01.x`–`03.x`)** | Serverless Session `2.3` (`Spark 3.5 LTS`, Premium) | `spark.dataproc.lightningEngine.runtime=native`, `spark.dataproc.executor.compute.tier=premium` |
| **Spark 4.0 Connect ML (`@try_remote_fit`, `VARIANT`, `01.4`, `06.1`)** | Serverless Session/Batch `3.0` (`Spark 4.0`, Standard) | `spark.sql.execution.arrow.pyspark.enabled=true`, `spark.sql.adaptive.enabled=true` |
| **Single-Node / Serverless L4 GPU XGBoost & DDP (`04.2`, `05.1`)** | Serverless Batch `3.0` (`Spark 4.0`, Premium + `l4`) | `spark.dynamicAllocation.enabled=false`, `spark.dataproc.executor.resource.accelerator.type=l4` |
| **Multi-GPU DeepSpeed ZeRO-2 & Ray-on-Spark (`05.2`)** | Dataproc on GCE `3.0-ml-ubuntu24` (`g2-standard-8`, `nvidia-l4`) | `dws_flex_start=True`, `--max-idle=30m`, `--no-address`, `spark.task.resource.gpu.amount=1.0` |
| **C4A Axion ARM64 Price-Performance Benchmark (`03.3`)** | Dataproc on GCE `2.3-ubuntu22` / `3.0` (`c4a-standard-4`, `hyperdisk-balanced`) | Compare stage throughput (rows/sec/vCPU) against x86 `c4-standard-4` / `n2-standard-4` |

## 7. Official Documentation References

- [Google Cloud Managed Service for Apache Spark Runtime Versions](https://docs.cloud.google.com/dataproc-serverless/docs/concepts/versions/dataproc-serverless-versions)
- [Google Cloud Lightning Engine (Native Query Execution) Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/lightning-engine)
- [Qualifying Workloads with `run-nqe-tool`](https://docs.cloud.google.com/dataproc/docs/guides/run-nqe-tool)
- [Apache Spark 4.x Spark Connect Overview](https://spark.apache.org/docs/latest/spark-connect-overview.html)

