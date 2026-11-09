# Architecture Blueprint 03: Managed Spark Lightning Engine (Apache Gluten + Meta Velox), AQE & C4A Axion ARM FinOps Topology

> **Scope:** Module 03 (`` `03_lightning_engine_and_acceleration` ``) — Managed Spark `2.3` Premium Native Query Execution (`spark.dataproc.lightningEngine.runtime=native`), Apache Gluten Substrait Translation, Meta Velox C++ Vectorized SIMD Operators, `UnifiedMemoryManager` Off-Heap Coexistence, `run-nqe-tool`, AQE Skew Joins, Iceberg SPJ, and Google Axion ARM (`c4a`) + DWS Flex Start FinOps
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md` `` | [Cheatsheet 01](../cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md)

## 1. Architectural Problem: The JVM Tax in Feature Engineering & Joins

Even with Project Tungsten's `WholeStageCodegen` and `UnsafeRow` binary layout, large-scale feature engineering pipelines (multi-way temporal joins, window aggregations, high-cardinality hash aggregations, and Parquet/Iceberg decompression) hit fundamental JVM architectural ceilings:
1. **JIT Warmup & Bytecode Instruction Limits:** Complex feature pipelines with $> 100$ derived columns exceed the JVM's `8,000`-byte method JIT inlining limit (`HugeMethodLimit`), falling back to interpreted virtual dispatch.
2. **Limited SIMD Vectorization:** Java bytecode running on standard JVM HotSpot cannot deterministically exploit modern 256-bit/512-bit AVX-512 or ARM Neon/SVE hardware SIMD intrinsics for string hashing, dictionary filtering, and vector arithmetic.
3. **Garbage Collection & Heap Pressure:** Shuffle buffers, hash probes, and string dictionaries allocated on the JVM heap trigger stop-the-world GC pauses when executor heaps exceed `32–64 GB`.

Google Cloud **Managed Service for Apache Spark Lightning Engine** eliminates this bottleneck by offloading Spark SQL and DataFrame physical operators from the JVM to a native C++ vectorized engine powered by **Apache Gluten** and **Meta Velox**.

## 2. Lightning Engine Execution Topology (Catalyst -> Apache Gluten -> Meta Velox)

```mermaid
flowchart TB
    subgraph ClientAndCatalyst["1. Spark Connect Client & Catalyst Logical/Physical Planner"]
        Q["PySpark DataFrame / Feature Pipeline<br/>(Joins, Window Aggs, Imputer, VectorAssembler)"]
        CAT["Catalyst Physical Plan<br/>(FileSourceScanExec, BroadcastHashJoinExec, HashAggregateExec)"]
        Q --> CAT
    end

    subgraph GlutenBridge["2. Apache Gluten Substrait Plan Translation & Fallback Guard"]
        VAL["Gluten Native Validation Pass<br/>(Checks operator, data type & expression support)"]
        SUB["Substrait Protobuf Plan<br/>(WholeStageTransformer -> Velox PlanNode DAG)"]
        FB["Row-to-Columnar / Columnar-to-Row Adapter<br/>(ColumnarToRowExec / VeloxToRow for unsupported UDFs)"]
        CAT --> VAL
        VAL -->|"Supported Native Operator"| SUB
        VAL -->|"Custom Python/JVM UDF"| FB
    end

    subgraph VeloxNative["3. Meta Velox C++ Vectorized Execution Engine (Off-Heap RAM)"]
        V1["Native Parquet / Iceberg Reader<br/>(Direct SIMD dictionary filter & RLE decoding)"]
        V2["Velox HashProbe & HashBuild<br/>(Cache-conscious C++ flat hash tables + Bloom filters)"]
        V3["Velox Vectorized Project & Aggregation<br/>(AVX-512 / ARM Neon SIMD on Arrow Vectors)"]
        V1 --> V2 --> V3
    end

    subgraph MemoryMgr["4. Spark UnifiedMemoryManager & Off-Heap Arrow Pool"]
        UMM["UnifiedMemoryManager<br/>(Dynamic borrowing between JVM Execution/Storage & Off-Heap Native Pool)"]
        SPILL["Encrypted Local SSD / Shuffle Service<br/>(Zero-GC native Arrow lz4/zstd spill)"]
    end

    SUB --> V1
    V3 <--> FB
    VeloxNative <--> UMM --> SPILL
```

### Runtime Activation Contract (`2.3` Serverless Premium vs. `3.0` GCE Cluster)
Understanding runtime version eligibility is essential when architecting Google Cloud Managed Spark pipelines:
- **Dataproc Serverless (Batches & Interactive `ManagedSparkSession`):** Native C++ Lightning Engine (`spark.dataproc.lightningEngine.runtime = native`) requires **Serverless Runtime `2.3`** with the **Premium tier** (`tier = "premium"`). On Serverless Runtime `3.0` (Spark `4.1.2`), the managed runtime automatically applies built-in JVM/Catalyst/AQE optimizations while native C++ Gluten/Velox offloading is targeted at Serverless `2.3` Premium and Dataproc GCE `2.2` / `2.3` / `3.0.2+` Enterprise clusters.
- **`spark_ml_lab` Integration:** Calling `get_spark_session(app_name, runtime_version="2.3", enable_lightning_nqe=True)` or `submit_serverless_batch(..., runtime_version="2.3", enable_lightning_nqe=True)` automatically sets `tier="premium"` and `spark.dataproc.lightningEngine.runtime="native"`.

## 3. `UnifiedMemoryManager` Off-Heap Coexistence & Qualification via `run-nqe-tool`

When Apache Gluten and Meta Velox execute inside a Spark executor, memory is split between the **JVM On-Heap pool** (for control structures, metadata, and any fallback JVM stages) and the **Off-Heap Native Arrow pool** (for Velox vectors, hash tables, and sort buffers):

$$\text{Total Container RAM} = M_{\text{JVM Heap}} + M_{\text{Off-Heap (Velox)}} + M_{\text{JVM Overhead}}$$

- Spark's `UnifiedMemoryManager` coordinates reservations with Gluten's `SparkAllocationListener`. When a Velox `HashBuild` or `OrderBy` operator requires additional memory, it requests an off-heap reservation from `UnifiedMemoryManager`. If the off-heap pool approaches capacity, `UnifiedMemoryManager` triggers deterministic native disk spilling (compressed via `lz4` or `zstd`) before the Linux OOM killer can terminate the executor container.
- **Workload Qualification (`run-nqe-tool`):** Before migrating a legacy fleet to Lightning Engine, engineers run the **Native Query Execution Qualification Tool (`run-nqe-tool`)** against existing Spark Event Logs (`gs://my-project-id-spark-staging/event-logs/`). The tool parses every `SparkListenerSQLExecutionStart` physical plan, computes the percentage of total stage CPU time eligible for Velox C++ offloading, flags fallback causes (such as opaque Java UDFs), and outputs an estimated speedup and TCO savings report.

## 4. AQE Skew Join Splitting & Iceberg Storage-Partitioned Joins (SPJ)

```mermaid
flowchart LR
    subgraph Before["1. Without AQE or SPJ (Straggler Bottleneck)"]
        B1["Key 'JFK_Airport' (45 GB)<br/>All rows routed to Partition 0"]
        B2["Keys 'Zone_2..263' (120 MB each)<br/>Partitions 1..199 finish in 4s"]
        B3["Executor 0 spills 45 GB to disk<br/>Stage hangs for 28 minutes"]
        B1 --> B3
    end

    subgraph AfterAQE["2. With AQE OptimizeSkewedJoin + Iceberg SPJ"]
        A1["AQE Runtime MapStatus Inspection<br/>Detects Partition 0 > max(5 * median, 64 MB)"]
        A2["Splits 'JFK_Airport' into 16 Sub-Partitions<br/>(0_0 .. 0_15) across 16 Idle Executors"]
        A3["Replicates Matching Right-Side Join Partition<br/>16 Parallel Velox HashJoin Tasks finish in 19s"]
        A4["Iceberg SPJ (Storage-Partitioned Join)<br/>Eliminates Shuffle completely when bucket keys match"]
        A1 --> A2 --> A3
        A4 --> A3
    end
```

### Mandatory AQE & Iceberg SPJ Configuration Flags
- `spark.sql.adaptive.enabled = true`
- `spark.sql.adaptive.coalescePartitions.enabled = true`
- `spark.sql.adaptive.skewJoin.enabled = true`
- `spark.sql.adaptive.skewJoin.skewedPartitionFactor = 5`
- `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes = 64MB`
- `spark.sql.sources.v2.bucketing.enabled = true` (Enables Iceberg Storage-Partitioned Joins)
- `spark.sql.sources.v2.bucketing.pushPartValues.enabled = true`
- `spark.sql.iceberg.planning.preserve-data-grouping = true`

## 5. Compute & FinOps Architecture Decision Matrix (C4A Axion ARM, Autotuning & DWS Flex Start)

| Compute / FinOps Pattern | Target Workload Profile | Configuration / Machine Family | Cost & Performance Impact |
| :--- | :--- | :--- | :--- |
| **Serverless Runtime `3.0` (Standard)** | Interactive Spark Connect (`pyspark.ml.*`), `VariantType` ETL, streaming `transformWithState` | `runtime_version="3.0"` (`Spark 4.1.2`), pay-per-DCU-second (`ttl="3600s"`) | Zero cluster idle cost; `<\$0.10` per typical interactive lesson session |
| **Serverless Runtime `2.3` Premium (Lightning Engine)** | Heavy SQL/DataFrame feature joins, window aggregations, large Iceberg scans | `runtime_version="2.3"`, `tier="premium"`, `spark.dataproc.lightningEngine.runtime="native"` | **2.2x–3.8x** faster scan/join wall-clock latency; lower net cost per TB processed |
| **Google C4A Axion ARM (`c4a-standard-*`)** | CPU-bound Dataproc GCE clusters running Lightning Engine or batch feature ETL | `c4a-standard-8` / `c4a-highmem-16` (Google Axion custom ARM64 Neoverse V2 cores) | Up to **30–45% better price-performance** and higher memory bandwidth vs. x86 equivalents |
| **Dataproc Serverless Autotuning** | Recurring scheduled KFP v2 feature & training batches (`07.2`) | `autotuningConfig.scenarios = ["SCALING", "BROADCAST_HASH_JOIN", "MEMORY"]` | Automatically rightsizes executor memory, shuffle partitions, and broadcast thresholds across runs |
| **DWS Flex Start (`allocationTimeout`)** | Ephemeral L4 GPU training batches (`04.2`, `05.1`) & GCE GPU clusters (`05.2`) | Dynamic Workload Scheduler Flex Start (`allocationTimeout="1800s"`) | Queues and provisions discounted/pooled L4 GPU capacity atomically without partial-allocation burn |
| **`venv-pack` Immutable Archive** | Custom Python packages (`xgboost`, `torch`, `pyiceberg`) on Serverless workers | `infra/build_venv_archive.py` -> `gs://my-project-id-spark-staging/envs/spark_ml_env.tar.gz#environment` | Zero runtime `pip install` latency or external PyPI network dependency at job launch |

## 6. Reference Code Pattern & Module 03 Lesson Alignment

```python
from spark_ml_lab.sessions import get_spark_session

# Launch Managed Spark 2.3 Premium with native C++ Lightning Engine (Gluten + Velox)
spark = get_spark_session(
    app_name="m03-lightning-engine-feature-join",
    runtime_version="2.3",
    enable_lightning_nqe=True,
    extra_conf={
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": "5",
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "64MB",
        "spark.sql.sources.v2.bucketing.enabled": "true",
        "spark.sql.sources.v2.bucketing.pushPartValues.enabled": "true",
        "spark.sql.iceberg.planning.preserve-data-grouping": "true",
    },
)
```

| Lesson Directory | Architectural Focus | Key Acceleration & FinOps Primitives |
| :--- | :--- | :--- |
| `` `03.1_lightning_engine_gluten_velox_and_nqe_qualification` `` | Native C++ Velox offloading (`2.3` Premium) & physical plan qualification | `spark.dataproc.lightningEngine.runtime=native`, `run-nqe-tool`, `WholeStageTransformer` |
| `` `03.2_adaptive_query_execution_skew_joins_and_iceberg_spj` `` | Skewed key detection/splitting, broadcast thresholds, Storage-Partitioned Joins | `OptimizeSkewedJoin`, Iceberg bucket-aligned `SPJ`, synthetic key salting fallback |
| `` `03.3_axion_arm_autotuning_venv_pack_and_dws_flex_start_finops` `` | Price-performance engineering, immutable dependency shipping & GPU queuing | `c4a-standard-*` Axion ARM, Autotuning scenarios, `venv-pack`, DWS `allocationTimeout="1800s"` |

## 7. Production Checklist & Official Documentation References

- [ ] Profile historical Spark event logs with `run-nqe-tool` to verify native operator coverage before enabling `spark.dataproc.lightningEngine.runtime=native`.
- [ ] Replace scalar Python UDFs with built-in `pyspark.sql.functions`, `vector_to_array`, or SQL expressions so Apache Gluten keeps the entire stage inside Meta Velox columnar memory without `ColumnarToRowExec` transitions.
- [ ] Enable Iceberg Storage-Partitioned Joins (`spark.sql.sources.v2.bucketing.enabled=true`) when joining two large fact tables partitioned by the same bucket transform (`bucket(16, PULocationID)`).
- [ ] Combine DWS Flex Start (`allocationTimeout="1800s"`), `--max-idle=30m` on GCE GPU clusters, and `spark_ml_lab.teardown` to enforce strict FinOps hygiene.

### Official Documentation Links
- [Google Cloud Managed Spark Lightning Engine (Native Query Execution) Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/lightning-engine)
- [Qualifying Workloads with `run-nqe-tool` on Google Cloud](https://docs.cloud.google.com/dataproc/docs/guides/run-nqe-tool)
- [Google Cloud C4A Axion ARM Virtual Machines on Dataproc](https://docs.cloud.google.com/compute/docs/general-purpose-machines#c4a_series)
- [Apache Spark 4.x Adaptive Query Execution (AQE) Performance Tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
