# Lecture 03 — Native Query Execution & Cloud FinOps: Lightning Engine (Apache Gluten & Meta Velox), AQE Skew Mitigation, and C4A Axion ARM

**Module Alignment:** `03_lightning_engine_and_acceleration` (Lessons `03.1` through `03.3`)  
**Runtime Contract:** Google Cloud Managed Service for Apache Spark Runtime `2.3` Premium (`spark.dataproc.lightningEngine.runtime=native`) & Runtime `3.0` (`3.0.2+` GCE C4A Axion ARM & DWS Flex Start)  
**Companion Navigation:** [`../README.md`](../README.md) · [`../00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb)

## 1. The Engineering Problem (Why Single-Node & Naive Distributed Code Fail)

Even after a feature engineering pipeline is decoupled via Spark Connect and backed by BigLake Iceberg tables, large-scale feature joins, rolling window aggregations, and multi-terabyte shuffles encounter three hardware and runtime walls on standard Java Virtual Machine (JVM) executors:

1. **JVM Instruction Overhead, Garbage Collection, and Absence of SIMD Vectorization:**
   Although Apache Spark's Tungsten `WholeStageCodegen` compiles SQL operators into tight Java bytecode loops over `UnsafeRow` buffers, JVM row-oriented execution still processes one record at a time, incurs JIT warm-up latency, and struggles to exploit wide CPU SIMD vector instructions (`AVX-512` on x86_64 and `NEON` / `SVE` on Google Axion ARM64 processors). On shuffle-heavy feature joins and high-cardinality hash aggregations, standard JVM executors become CPU-bound and suffer stop-the-world Garbage Collection pauses when heap occupancy crosses 75%.
2. **Power-Law Key Skew Paralyzing Reducer Tasks (The Straggler Partition Wall):**
   Real-world lakehouse join keys (such as anonymous guest sessions, default merchant IDs, or popular metropolitan regions) follow severe Zipf/power-law distributions. In a standard Sort-Merge Join or Shuffled Hash Join across 200 shuffle partitions, 199 tasks finish in 8 seconds while a single reducer assigned the hot key spills 45 GB to local disk and runs for 40 minutes—holding the entire cluster hostage and wasting 99.5% of provisioned executor vCPU-hours.
3. **Unoptimized Cloud Compute Unit Cost (x86 On-Demand vs. Axion ARM + DWS Flex Start + Autotuning):**
   Running every batch feature backfill and hyperparameter sweep on static x86 instances without Dynamic Allocation, Serverless Autotuning, `venv-pack` dependency shipping, or Google C4A Axion ARM / Dynamic Workload Scheduler (DWS) Flex Start pricing results in 2.5x–4x higher cost per terabyte processed.

Module `03` tackles all three bottlenecks by combining **Google Cloud Lightning Engine (`spark.dataproc.lightningEngine.runtime=native`, powered by Apache Gluten and Meta Velox C++ vectorized execution)**, **qualification diagnostics (`run-nqe-tool`)**, **Adaptive Query Execution (`OptimizeSkewedJoin`) paired with Iceberg Storage-Partitioned Joins (SPJ) and deterministic key salting**, and **C4A Axion ARM64 + Serverless Autotuning + DWS Flex Start FinOps**.

## 2. Core Mental Model & Visual Intuition

To understand how **Lightning Engine** accelerates Apache Spark without requiring a single line of PySpark code changes, visualize the Spark executor as a **hybrid dual-runtime container** where **Catalyst** remains the logical query planner, **Apache Gluten** acts as the middle-tier plan translator (`Substrait` protobuf IR), and **Meta Velox** serves as the native C++ SIMD columnar execution kernel operating over off-heap Apache Arrow memory buffers coordinated by Spark's `UnifiedMemoryManager`.

When Catalyst finishes optimizing a physical plan on a Lightning Engine cluster (`runtime_version="2.3"` Premium on Serverless or `3.0.2+` on Dataproc GCE):
1. **Substrait Plan Translation (`Gluten`):** The Apache Gluten plugin inspects each physical operator in the Catalyst DAG (`BatchScan`, `Filter`, `Project`, `HashAggregate`, `BroadcastHashJoin`, `ShuffledHashJoin`, `Sort`, `Window`). Supported operators are replaced by native Gluten nodes (`NativeFileScan`, `FilterExecTransformer`, `HashAggregateExecTransformer`, `ShuffledHashJoinExecTransformer`) and serialized into a cross-language **Substrait** plan.
2. **Native C++ Vectorized Execution (`Velox`):** Gluten passes the Substrait plan across JNI to the C++ **Velox** engine. Instead of row-by-row `UnsafeRow` iteration, Velox processes columnar **Arrow-compatible `RowVector` batches** using SIMD instructions (`AVX-512` / ARM `NEON`), cache-conscious hash tables, and vectorized Parquet decoding.
3. **Coordinated Off-Heap Memory (`UnifiedMemoryManager`):** Velox does not allocate unmanaged C++ memory behind Spark's back. Every native Velox allocation requests off-heap memory reservations through a JNI ReservationListener wired directly into Spark's `UnifiedMemoryManager`. If off-heap pressure rises, `UnifiedMemoryManager` triggers deterministic Velox operator spilling to disk, preventing container OOM kills (`exit code 137`).
4. **Automatic Operator Fallback (`RowToVeloxColumnar` / `VeloxColumnarToRow`):** If a query contains a custom Java/Scala UDF or an unsupported operator, Gluten inserts zero-crash columnar-to-row boundary adapters around that single operator and executes the rest of the DAG in native C++.

```mermaid
flowchart TB
    subgraph Planner["Spark Driver (Catalyst & Apache Gluten Plugin)"]
        SQL["PySpark DataFrame / Spark SQL Query"]
        Cat["Catalyst Physical Plan<br/>(AQE + SPJ + Predicate Pushdown)"]
        Glut["Apache Gluten Rule Engine<br/>(Operator Validation & Substrait IR)"]
    end

    subgraph Exec["Managed Spark Executor Container (JVM + Native C++)"]
        UMM["Spark UnifiedMemoryManager<br/>(On-Heap + Off-Heap Reservation Bridge)"]
        Velox["Meta Velox C++ Vectorized Engine<br/>(SIMD Columnar Vectors & Hash Tables)"]
        Fallback["JVM WholeStageCodegen Fallback<br/>(VeloxColumnarToRow Only When Required)"]
        Shuffle["Columnar Arrow Shuffle Writer<br/>(LZ4 / ZSTD Vector Compression)"]
    end

    SQL --> Cat --> Glut
    Glut -->|"Supported Operators (Substrait Proto)"| Velox
    Glut -->|"Unsupported Custom UDF"| Fallback
    Velox <-->|"JNI Memory Reservation & Spill"| UMM
    Velox --> Shuffle
```

## 3. Mathematical Foundations & 3x3 Hand-Calculated Numerical Example

Let us formalize the exact quantitative rules governing **Adaptive Query Execution (AQE) skew partition detection and splitting (`OptimizeSkewedJoin`)**, **UnifiedMemoryManager off-heap reservation sizing**, and **FinOps cost-per-TB normalization**, followed by a complete **3-partition by 3-metric hand-calculated walkthrough**.

### 3.1 AQE Skew Detection Criterion & Target Split Count
During a shuffle join $L \bowtie_{k} R$, AQE pauses at the map-stage shuffle barrier and inspects the exact byte size $B_p$ of each post-shuffle reducer partition $p \in \lbrace 0, 1, \dots, P - 1 \rbrace$ from the MapOutputTracker metadata:

1. **Median Partition Byte Size:**
   Let $B_{(1)} \le B_{(2)} \le \dots \le B_{(P)}$ be the sorted partition byte sizes. The sample median is:
   $$M_{\text{med}} = \begin{cases} B_{((P+1)/2)} & \text{if } P \text{ is odd} \cr \frac{1}{2}\left(B_{(P/2)} + B_{(P/2 + 1)}\right) & \text{if } P \text{ is even} \end{cases}$$
2. **AQE Skew Threshold (`skewedPartitionFactor` = $\alpha$, `skewedPartitionThresholdInBytes` = $T_{\min}$):**
   By default in Spark, $\alpha = 5.0$ (`spark.sql.adaptive.skewJoin.skewedPartitionFactor`) and $T_{\min} = 256\text{ MB}$ (or tuned to $64\text{ MB}$ on mid-sized tables via `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes`). A partition $p$ is classified as **skewed** if and only if:
   $$B_p > \tau_{\text{skew}} \quad \text{where} \quad \tau_{\text{skew}} = \max\left(\alpha \cdot M_{\text{med}}, \thinspace T_{\min}\right)$$
3. **Sub-Partition Split Count ($K_p$):**
   Let $B_{\text{target}} = \max\left(M_{\text{med}}, \thinspace B_{\text{advisory}}\right)$ where $B_{\text{advisory}}$ is `spark.sql.adaptive.advisoryPartitionSizeInBytes` (default $64\text{ MB}$). A skewed partition $p$ is dynamically split into $K_p$ parallel sub-tasks, while the matching partition on the opposite side of the join is replicated $K_p$ times:
   $$K_p = \max\left(1, \thinspace \left\lceil \frac{B_p}{B_{\text{target}}} \right\rceil\right)$$

### 3.2 `UnifiedMemoryManager` On-Heap + Off-Heap Allocation Model
For an executor container provisioned with total physical RAM $M_{\text{container}}$ under YARN / Kubernetes / Serverless Spark:
1. **Off-Heap Native Pool (`spark.memory.offHeap.size` = $M_{\text{off}}$):** Dedicated to Meta Velox C++ columnar vectors, hash tables, and Arrow buffers when `spark.memory.offHeap.enabled = true`.
2. **JVM Heap ($M_{\text{heap}}$) & Container Overhead ($M_{\text{overhead}}$):**
   $$M_{\text{container}} = M_{\text{heap}} + M_{\text{off}} + M_{\text{overhead}}$$
   Inside the JVM, `UnifiedMemoryManager` manages the unified pool $M_{\text{unified}} = \beta (M_{\text{heap}} - 300\text{ MB}) + M_{\text{off}}$ (with $\beta = 0.60$ default `spark.memory.fraction`), dynamically borrowing between execution (shuffles/joins) and storage (cached blocks).

### 3.3 3x3 Hand-Calculated Numerical Example
Consider a 3-partition shuffle stage ($P = 3$: Partition 0, Partition 1, Partition 2) configured with AQE skew parameters $\alpha = 5.0$, $T_{\min} = 64\text{ MB}$, and $B_{\text{advisory}} = 64\text{ MB}$. Let us work the exact AQE skew threshold, sub-partition split factor $K_p$, and per-task wall-clock duration across the 3 partitions by hand:

| Partition $p$ | Post-Shuffle Size $B_p$ (MB) | Median & Skew Threshold $\tau_{\text{skew}} = \max(5 M_{\text{med}}, 64)$ | Skew Classification ($B_p > \tau_{\text{skew}}$?) | Target Sub-Task Split Count $K_p = \lceil B_p / B_{\text{target}} \rceil$ | Pre-AQE Task Latency at $16\text{ MB/s}$ (s) | Post-AQE Max Sub-Task Latency at $16\text{ MB/s}$ (s) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Partition 0** | $12\text{ MB}$ | $M_{\text{med}} = 16\text{ MB}$, $\tau_{\text{skew}} = \max(80, 64) = \mathbf{80\text{ MB}}$ | $12 \le 80$ (**Normal**) | $K_0 = \mathbf{1}$ (Coalesced with Partition 1) | $12 / 16 = \mathbf{0.75\text{ s}}$ | $(12 + 16) / 16 = \mathbf{1.75\text{ s}}$ (Coalesced) |
| **Partition 1** | $16\text{ MB}$ | $M_{\text{med}} = 16\text{ MB}$, $\tau_{\text{skew}} = \max(80, 64) = \mathbf{80\text{ MB}}$ | $16 \le 80$ (**Normal**) | $K_1 = \mathbf{1}$ (Coalesced with Partition 0) | $16 / 16 = \mathbf{1.00\text{ s}}$ | Merged into 28 MB coalesced task ($\mathbf{1.75\text{ s}}$) |
| **Partition 2** | $320\text{ MB}$ | $M_{\text{med}} = 16\text{ MB}$, $\tau_{\text{skew}} = \max(80, 64) = \mathbf{80\text{ MB}}$ | $320 > 80$ (**Skewed!**) | $K_2 = \lceil 320 / 64 \rceil = \mathbf{5\text{ sub-tasks}}$ | $320 / 16 = \mathbf{20.00\text{ s}}$ (Straggler!) | $(320 / 5) / 16 = 64 / 16 = \mathbf{4.00\text{ s}}$ |

#### Step-by-Step Hand Verification
1. **Step 1 — Computing Median $M_{\text{med}}$ and Skew Threshold $\tau_{\text{skew}}$:**
   - Sorted partition sizes across the $P = 3$ partitions: $B_{(1)} = 12\text{ MB}$, $B_{(2)} = 16\text{ MB}$, $B_{(3)} = 320\text{ MB}$.
   - Sample median: $M_{\text{med}} = B_{(2)} = 16\text{ MB}$.
   - Skew threshold: $\tau_{\text{skew}} = \max(\alpha \cdot M_{\text{med}}, T_{\min}) = \max(5.0 \times 16\text{ MB}, 64\text{ MB}) = \max(80\text{ MB}, 64\text{ MB}) = 80\text{ MB}$.
2. **Step 2 — Evaluating Partition Coalescing (`CoalesceShufflePartitions`) and Skew Splitting (`OptimizeSkewedJoin`):**
   - Partitions 0 ($12\text{ MB}$) and 1 ($16\text{ MB}$) are both below $\tau_{\text{skew}} = 80\text{ MB}$ and their combined size ($12 + 16 = 28\text{ MB}$) is below $B_{\text{advisory}} = 64\text{ MB}$. AQE's `CoalesceShufflePartitions` rule merges them into a single $28\text{ MB}$ task, saving task scheduling overhead.
   - Partition 2 ($320\text{ MB}$) exceeds $\tau_{\text{skew}} = 80\text{ MB}$ by $4\times$. With $B_{\text{target}} = \max(M_{\text{med}}, B_{\text{advisory}}) = \max(16\text{ MB}, 64\text{ MB}) = 64\text{ MB}$, AQE splits Partition 2 into $K_2 = \lceil 320 / 64 \rceil = 5$ parallel sub-tasks of $64\text{ MB}$ each (`CustomShuffleReader` with `isSkewed=true`).
3. **Step 3 — Stage Latency Speedup:**
   - Before AQE skew splitting, stage wall-clock time is bounded by the slowest straggler task: $\max(0.75, 1.00, 20.00) = 20.00\text{ seconds}$.
   - After AQE coalescing and 5-way skew splitting across 6 available executor cores, stage wall-clock time drops to $\max(1.75, 4.00) = 4.00\text{ seconds}$—an immediate **$5.0\times$ stage speedup** with zero manual SQL rewrite!

## 4. Distributed Engine Internals

### 4.1 Managed Spark Runtime Matrix for Lightning Engine (`2.3` vs. `3.0`)
Understanding the exact Google Cloud Managed Service for Apache Spark runtime version matrix is essential when enabling native query execution:
1. **Dataproc Serverless Interactive Sessions & Batches (`runtime_version="2.3"` Premium Tier):**
   On Serverless Spark, the native Gluten/Velox C++ **Lightning Engine** (`spark.dataproc.lightningEngine.runtime = "native"`) is currently supported on **Serverless Runtime `2.3` (Premium tier)**, while Serverless Runtime `3.0` (Apache Spark `4.1.2`) runs Lightning Engine's enhanced AQE/columnar optimizations on standard tier and awaits upcoming native C++ rollout. Therefore, `spark_ml_lab.sessions.get_spark_session(..., runtime_version="2.3", enable_lightning_nqe=True)` targets `2.3` when demonstrating native C++ Gluten/Velox execution on Serverless, and targets `3.0` (`4.1.2`) for Spark Connect ML, `VariantType`, and GPU workloads.
2. **Dataproc on Compute Engine Clusters (`3.0.2+` Image Version):**
   On Dataproc GCE clusters (including **C4A Axion ARM** `c4a-standard-*` and x86 `n2`/`c3` machine families), Lightning Engine native execution is supported on **Dataproc GCE image `3.0.2+`** as well as `2.2` / `2.3` Premium tier clusters.
3. **Qualification & Speedup Estimation (`run-nqe-tool`):**
   Google Cloud provides the Native Query Execution qualification tool (`run-nqe-tool`) which parses Spark event logs (`gs://my-project-id-spark-staging/event-logs/...`) from existing JVM jobs, measures the fraction of CPU time spent in Velox-compatible operators, and outputs a per-application speedup and DCU savings forecast before you migrate production pipelines.

### 4.2 Iceberg Storage-Partitioned Joins (SPJ) & Key Salting Internals
While AQE's `OptimizeSkewedJoin` splits skewed partitions *after* the map-side shuffle write, two complementary techniques eliminate or balance the shuffle *before* map tasks write a single byte to network shuffle buffers:
1. **Iceberg Storage-Partitioned Join (SPJ):**
   When two BigLake Iceberg tables share an identical bucket/partition transform on the join key (for example, ` days(event_ts)` or `bucket(64, customer_id)`), enabling:
   - `spark.sql.sources.v2.bucketing.enabled = true`
   - `spark.sql.sources.v2.bucketing.pushPartValues.enabled = true`
   - `spark.sql.iceberg.planning.preserve-data-grouping = true`
   allows Catalyst to align co-located bucket files directly in the `BatchScan` stage and execute a **shuffle-free join** (`Exchange` nodes disappear completely from `df.explain("formatted")`).
2. **Deterministic Salt-Broadcast Replication (For Non-Join Aggregations & Unbucketed Extreme Skew):**
   When a `GROUP BY` or unbucketed join has a single hot key exceeding 50% of the table, appending a random salt $s \in \lbrace 0, 1, \dots, S - 1 \rbrace$ to the left table's join key (`concat(key, '_', floor(rand(42) * S))`) and exploding the right lookup table across `array(0, ..., S-1)` distributes the map-side shuffle write evenly across $S$ network streams.

```mermaid
sequenceDiagram
    participant Map as "Map Stage Tasks<br/>(Velox Native Scan & Hash)"
    participant Tracker as "MapOutputTracker<br/>(Partition Byte Histogram)"
    participant AQE as "Catalyst AQE Coordinator<br/>(OptimizeSkewedJoin)"
    participant Red as "Reducer Tasks<br/>(CustomShuffleReader + Velox Join)"

    Map->>Tracker: "1. Emit Shuffle MapStatus (B_0=12MB, B_1=16MB, B_2=320MB)"
    Tracker->>AQE: "2. Report Partition Sizes at Stage Barrier"
    AQE->>AQE: "3. Compute M_med=16MB, tau_skew=80MB -> Flag Partition 2"
    AQE->>Red: "4. Coalesce (P0+P1 -> 1 Task) & Split (P2 -> 5 Skew Sub-Tasks)"
    Red-->>AQE: "5. Complete Native Velox ShuffledHashJoin in 4.0s (5x Speedup)"
```

## 5. GCP + Open Source Reference Architecture

Our benchmark chart (`../assets/03_lightning_engine_velox_vs_jvm_benchmark.png`) compares stage wall-clock execution time and normalized cost per terabyte across four configurations: Standard JVM (`n2-standard-8`), Lightning Engine (`Gluten` + `Velox` on x86), Lightning Engine on **Google C4A Axion ARM** (`c4a-standard-8`), and Axion paired with **Dynamic Workload Scheduler (DWS) Flex Start**.

![Lightning Engine Velox vs Standard JVM Benchmark](../assets/03_lightning_engine_velox_vs_jvm_benchmark.png)

### Three-Pillar Acceleration & FinOps Architecture (`03_lightning_engine_and_acceleration`)
1. **Lesson `03.1` (Lightning Engine Native Execution — Gluten & Velox):** Launching `ManagedSparkSession` and Serverless Batches with `runtime_version="2.3"` and `spark.dataproc.lightningEngine.runtime="native"`, inspecting `VeloxColumnarToRow` / `HashAggregateExecTransformer` nodes in physical plans, sizing `UnifiedMemoryManager` off-heap pools, and running `run-nqe-tool` qualification analytics.
2. **Lesson `03.2` (AQE Skew Mitigation, Storage-Partitioned Joins & Salting):** Configuring `spark.sql.adaptive.skewJoin.*`, verifying `CustomShuffleReader` skew markers on power-law joins, enabling zero-shuffle Iceberg SPJ on bucketed tables, and implementing deterministic salt-explode fallback.
3. **Lesson `03.3` (C4A Axion ARM64, Serverless Autotuning, `venv-pack` & DWS Flex Start FinOps):** Compiling portable Python dependency archives (`infra/build_venv_archive.py`), attaching autotuning scenarios (`MEMORY`, `SCALING`, `BROADCAST_HASH_JOIN`), comparing x86 vs. C4A Axion ARM price-performance, and enforcing zero-orphan ledger teardown (`teardown_owner`).

## 6. Annotated Production Code Walkthrough

### 6.1 Enabling Lightning Engine (`Gluten` + `Velox`) & Inspecting Native Operators (`03.1`)

```python
from pyspark.sql import DataFrame, SparkSession, functions as F
from spark_ml_lab import get_spark_session, teardown_owner, verify_gcp_preflight


def build_lightning_engine_conf(off_heap_gb: int = 8) -> dict[str, str]:
    """Return Spark properties for Managed Spark 2.3 Lightning Engine (Gluten + Velox)."""
    return {
        "spark.dataproc.engine": "lightningEngine",
        "spark.dataproc.lightningEngine.runtime": "native",
        "spark.memory.offHeap.enabled": "true",
        "spark.memory.offHeap.size": f"{off_heap_gb}g",
        "spark.memory.fraction": "0.65",
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
    }


def verify_native_velox_plan(df: DataFrame) -> dict[str, object]:
    """Extract formatted physical plan and verify Gluten/Velox native operator coverage."""
    # Capture explain string from remote Spark Connect driver
    plan_txt = df._sc_jvm_plan if hasattr(df, "_sc_jvm_plan") else ""
    if not plan_txt:
        # Standard Spark 4.x / 3.5+ Spark Connect explain capture
        import io
        import contextlib

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            df.explain("formatted")
        plan_txt = buf.getvalue()

    native_markers = (
        "VeloxColumnarToRow",
        "RowToVeloxColumnar",
        "ExecTransformer",
        "NativeFileScan",
        "ColumnarExchange",
    )
    matched = [m for m in native_markers if m in plan_txt]
    return {
        "has_native_operators": len(matched) > 0,
        "matched_markers": matched,
        "plan_excerpt": "\n".join(plan_txt.splitlines()[:25]),
    }
```

### 6.2 AQE Skew Splitting, Iceberg SPJ & Deterministic Key Salting (`03.2`)

```python
from pyspark.sql import DataFrame, SparkSession, functions as F


def configure_aqe_and_iceberg_spj(spark: SparkSession) -> None:
    """Tune AQE skew thresholds and enable Iceberg Storage-Partitioned Joins (SPJ)."""
    settings = {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": "3.0",
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "33554432",  # 32 MB
        "spark.sql.adaptive.advisoryPartitionSizeInBytes": "33554432",  # 32 MB
        "spark.sql.sources.v2.bucketing.enabled": "true",
        "spark.sql.sources.v2.bucketing.pushPartValues.enabled": "true",
        "spark.sql.iceberg.planning.preserve-data-grouping": "true",
        "spark.sql.sources.v2.bucketing.partiallyClusteredDistribution.enabled": "true",
    }
    for k, v in settings.items():
        spark.conf.set(k, v)


def execute_salted_skew_join(
    fact_df: DataFrame,
    dim_df: DataFrame,
    join_key: str,
    salt_buckets: int = 8,
) -> DataFrame:
    """Eliminate extreme map-side hot-key skew via deterministic K-way salt replication."""
    salted_fact = fact_df.withColumn(
        "_salt_id",
        F.pmod(F.xxhash64(F.monotonically_increasing_id()), F.lit(salt_buckets)).cast("int"),
    ).withColumn(
        "_salted_key",
        F.concat_ws("#", F.col(join_key).cast("string"), F.col("_salt_id").cast("string")),
    )

    salt_array = F.array(*[F.lit(i) for i in range(salt_buckets)])
    replicated_dim = (
        dim_df.withColumn("_salt_id", F.explode(salt_array))
        .withColumn(
            "_salted_key",
            F.concat_ws("#", F.col(join_key).cast("string"), F.col("_salt_id").cast("string")),
        )
        .drop(join_key)
    )

    return (
        salted_fact.join(replicated_dim, on="_salted_key", how="inner")
        .drop("_salt_id", "_salted_key")
    )
```

### 6.3 Lesson-by-Lesson Implementation Map Across Module `03`

| Lesson Directory | Core Engine & FinOps Primitives | Target Runtime & Catalogs | Key Verification Invariants |
| :--- | :--- | :--- | :--- |
| **`03.1_lightning_engine_gluten_velox_native_execution`** | `runtime_version="2.3"`, `spark.dataproc.lightningEngine.runtime="native"`, `Gluten`, `Velox`, `UnifiedMemoryManager`, `run-nqe-tool` | Managed Spark `2.3` Premium & `3.0`, `project_lakehouse.silver.nyc_taxi_sample` | Off-heap Arrow memory pool explicitly configured; `run-nqe-tool` qualification report quantifies native operator coverage and speedup. |
| **`03.2_aqe_skew_joins_spj_and_shuffle_tuning`** | `OptimizeSkewedJoin`, `CoalesceShufflePartitions`, Iceberg SPJ (`v2.bucketing.enabled`), deterministic salt-explode join | Managed Spark `3.0`, `project_lakehouse.silver.ecommerce_orders`, `project_lakehouse.gold.customer_order_features` | Power-law skew trigger verified in Stage 5 Break-It; AQE and SPJ reduce straggler partition variance by over 4x. |
| **`03.3_axion_arm_autotuning_venv_pack_and_finops`** | `c4a-standard-4` / `c4a-standard-8` (Google Axion ARM64), `autotuningConfig.scenarios`, `venv-pack`, DWS `flex-start`, `.RunLedger` teardown | Managed Spark Serverless Batch + GCE C4A Axion profile | Portable `venv` archive URI verified; DWS Flex Start + C4A Axion TCO matrix calculated; `teardown_owner` leaves zero active sessions/batches. |

### 6.4 Worked Solutions to Self-Check Review Questions

#### Solution 1 — Apache Gluten, Meta Velox & `UnifiedMemoryManager` Coexistence
- **Apache Gluten** is a Spark SQL plugin that intercepts Catalyst's physical plan, validates operator and data-type support, and translates supported JVM physical subtrees into a language-neutral **Substrait** protobuf plan.
- **Meta Velox** is the native C++ vectorized execution library invoked by Gluten over JNI to execute scans, filters, projections, hash joins, and aggregations over columnar Arrow memory batches using CPU SIMD instructions.
- **`UnifiedMemoryManager`** coordinates memory between the JVM and Velox: Velox registers a JNI memory allocator listener with Spark's `UnifiedMemoryManager` so every off-heap C++ buffer reservation (`spark.memory.offHeap.size`) is tracked against the executor's unified memory ceiling and triggers coordinated disk spilling before the Linux kernel OOM-killer can terminate the container.

#### Solution 2 — AQE Skew Threshold & Sub-Task Split Calculation
Given $P = 5$ post-shuffle partitions with sizes $B = [10, 14, 15, 18, 450]\text{ MB}$, $\alpha = 5.0$, $T_{\min} = 64\text{ MB}$, and $B_{\text{advisory}} = 64\text{ MB}$:
1. Sorted median ($P = 5$ is odd, index 3): $M_{\text{med}} = 15\text{ MB}$.
2. Skew threshold: $\tau_{\text{skew}} = \max(5.0 \times 15\text{ MB}, 64\text{ MB}) = \max(75\text{ MB}, 64\text{ MB}) = \mathbf{75\text{ MB}}$.
3. Partition 5 ($450\text{ MB} > 75\text{ MB}$) is flagged as skewed. Target sub-partition size is $B_{\text{target}} = \max(15\text{ MB}, 64\text{ MB}) = 64\text{ MB}$, so AQE splits Partition 5 into $K_5 = \lceil 450 / 64 \rceil = \lceil 7.03125 \rceil = \mathbf{8\text{ parallel sub-tasks}}$ of $\approx 56.25\text{ MB}$ each, while coalescing the first four partitions ($10 + 14 + 15 + 18 = 57\text{ MB} \le 64\text{ MB}$) into **1 coalesced task** (9 tasks total instead of 1 straggler + 4 tiny tasks).

#### Solution 3 — When Gluten Falls Back to JVM (`VeloxColumnarToRow`)
Gluten inserts a `VeloxColumnarToRow` -> JVM operator -> `RowToVeloxColumnar` transition whenever a query invokes:
1. An arbitrary Java/Scala row-oriented UDF or Hive GenericUDF that has no native C++ Velox registry equivalent.
2. Certain niche data types or complex nested expressions not yet enabled in the active Gluten operator configuration.
Excessive back-and-forth transitions inside a tight inner loop add columnar-to-row conversion overhead; `run-nqe-tool` and `df.explain("formatted")` allow engineers to replace custom UDFs with native Spark SQL higher-order functions (`transform`, `filter`, `aggregate`) so the entire stage remains in Velox columnar memory.

#### Solution 4 — C4A Axion ARM64 & `venv-pack` Architecture Portability
Python wheels containing compiled C/C++/Rust extensions (`pyarrow`, `numpy`, `scipy`, `xgboost`, `confluent-kafka`) embed architecture-specific ELF shared libraries (`manylinux_2_28_x86_64` vs. `manylinux_2_28_aarch64`). If you build a `venv-pack` archive on an x86_64 Cloudtop workstation and attach it to a `c4a-standard-8` (ARM64) Dataproc cluster, importing `pyarrow` fails with `ImportError: ... wrong ELF class / incompatible architecture`. Always build architecture-matched `venv-pack` archives (or use pure-Python wheels + runtime base image packages) matching the target executor CPU architecture (`x86_64` vs. `aarch64`).

## 7. Distributed Failure Modes & "Break-It" Forensics

| Lab | Failure Mode ("Break-It at Scale") | Symptom / Exception Signature | Root Cause in Lightning Engine / AQE / YARN | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`03.1`** | Enabling native C++ execution without sufficient off-heap memory or wrapping every expression in custom Python/Java UDFs | High `VeloxColumnarToRow` transition count or native off-heap reservation spill | Native C++ hash tables and Arrow batches allocate from `spark.memory.offHeap.size`; row UDFs force costly columnar-to-row transitions. | Allocate 40%–50% of container RAM to `spark.memory.offHeap.size` (`spark.memory.offHeap.enabled=true`) and replace row UDFs with native Spark SQL functions. |
| **`03.2`** | Disabling AQE (`spark.sql.adaptive.enabled=false`) on a Zipf-skewed 100M-row join with `autoBroadcastJoinThreshold=-1` | 199 tasks finish in $< 5\text{ s}$; 1 straggler task spills decenas of GBs to disk and times out | Standard Sort-Merge Join hashes all rows with `merchant_id = 'DEFAULT'` to a single reducer task ID `hash(key) % 200`. | Enable `spark.sql.adaptive.enabled=true` + `spark.sql.adaptive.skewJoin.enabled=true`, bucket Iceberg tables for SPJ, or apply $K$-way key salting. |
| **`03.3`** | Leaving interactive `ManagedSparkSession` clusters running overnight without `ttl` or owner-scoped ledger teardown | Unexpected overnight DCU/vCPU billing on idle sessions | Interactive Spark Connect sessions hold warm driver and executor containers until explicitly stopped or expired by TTL. | Always configure `ttl="3600s"` (or `"1800s"`) at session creation and execute `teardown_owner(owner_tag)` inside a `finally:` block or Stage 8 cleanup cell. |

## 8. Architectural Decision Matrix

Use the matrix below to choose the optimal Managed Spark execution tier, hardware family, and join strategy on Google Cloud:

| Workload Profile | Recommended Runtime & Machine Tier | Required Spark / Cloud Configuration | Expected Speedup & FinOps Impact |
| :--- | :--- | :--- | :--- |
| **Heavy Parquet/Iceberg Joins, Aggregations & Window Functions** | **Managed Spark `2.3` Premium (`Lightning Engine` Native C++) or GCE `3.0.2+` Lightning Engine** | `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`, `spark.memory.offHeap.enabled=true` | **$2.4\times$–$3.6\times$ faster** stage execution and up to **55% lower cost/TB** via Meta Velox C++ SIMD vectorization. |
| **CPU-Bound ETL & Feature Backfills on Dataproc GCE** | **Google C4A Axion ARM64 (`c4a-standard-8` / `c4a-highmem-16`)** | `--worker-machine-type=c4a-standard-8`, `--image-version=3.0-ubuntu24` (or `2.3`) | Up to **30%–45% better price-performance** vs. comparable x86 instances on JVM and native C++ workloads. |
| **Recurring Scheduled Batch Feature Pipelines with Recurring Skew** | **Serverless Spark Batch + Autotuning + Iceberg SPJ** | `autotuningConfig.scenarios=[SCALING, BROADCAST_HASH_JOIN, MEMORY]`, bucketed Iceberg tables with `v2.bucketing.enabled=true` | Autotuning right-sizes executor memory/cores automatically across runs; SPJ eliminates shuffle network I/O entirely. |
| **Fault-Tolerant Batch Training & Large Backfills** | **DWS Flex Start + Spot/Preemptible Secondary Workers (Shuffle on Primary Disk/GCS)** | `provisioningModel=FLEX_START`, `maxWaitDuration=1800s`, Enhanced Flexibility Mode (EFM) for shuffle resilience | **40%–65% compute discount** without losing shuffle map outputs when secondary spot nodes cycle. |

## 9. Self-Check Review Questions & Official Documentation Links

### Self-Check Review Questions
1. **Gluten + Velox + `UnifiedMemoryManager` Architecture:** Explain how Apache Gluten and Meta Velox execute a `HashAggregate` over an Iceberg Parquet table without allocating Java objects on the JVM heap. How does `UnifiedMemoryManager` prevent native C++ memory allocations from exceeding the YARN/container physical memory limit?
2. **AQE Skew Calculation:** A shuffle stage with $P = 5$ partitions produces partition sizes $[10\text{ MB}, 14\text{ MB}, 15\text{ MB}, 18\text{ MB}, 450\text{ MB}]$. With `skewedPartitionFactor = 5.0`, `skewedPartitionThresholdInBytes = 64 MB`, and `advisoryPartitionSizeInBytes = 64 MB`, calculate the exact median $M_{\text{med}}$, skew threshold $\tau_{\text{skew}}$, and the number of sub-partitions $K_5$ into which Partition 5 is split.
3. **Physical Plan Forensics:** When inspecting `df.explain("formatted")` on a Lightning Engine cluster, what causes `VeloxColumnarToRow` and `RowToVeloxColumnar` adapters to appear in the middle of a stage, and how can you refactor a query to eliminate them?
4. **C4A Axion ARM Packaging:** Why must you verify wheel architecture (`x86_64` vs. `aarch64`) when shipping a `venv-pack` `.tar.gz` archive to a Dataproc C4A Axion cluster?

### Official Documentation References
- [Google Cloud Managed Service for Apache Spark Lightning Engine Overview](https://docs.cloud.google.com/dataproc-serverless/docs/guides/lightning-engine)
- [Google Cloud Native Query Execution Qualification Tool (`run-nqe-tool`)](https://docs.cloud.google.com/dataproc/docs/guides/run-nqe-tool)
- [Apache Gluten (Incubating) & Meta Velox Substrait Architecture Documentation](https://gluten.apache.org/docs/)
- [Meta Velox Unified C++ Vectorized Execution Engine Documentation](https://velox-lib.io/)
- [Apache Spark Adaptive Query Execution (AQE) & Skew Join Optimization](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
- [Google Cloud C4A Axion ARM Virtual Machines on Dataproc](https://docs.cloud.google.com/compute/docs/general-purpose-machines#c4a_series)

### 6.5 Deep Dive: Formatted Physical Plan Comparison (Standard JVM vs. Lightning Engine Velox)

To see exactly what changes inside Catalyst when `spark.dataproc.lightningEngine.runtime = "native"` is enabled on Managed Spark `2.3` Premium (or Dataproc GCE `3.0.2+`), compare the `df.explain("formatted")` output of a 100-million-row Iceberg hash join and aggregation across both engines:

```text
=== [A] Standard JVM Physical Plan (WholeStageCodegen over UnsafeRow) ===
* HashAggregate (8)
+- Exchange hashpartitioning(pickup_location_id#14, 200), ENSURE_REQUIREMENTS (7)
   +- * HashAggregate (6)
      +- * Project (5)
         +- * BroadcastHashJoin Inner BuildRight (4)
            :- * Filter (3)
            :  +- * ColumnarToRow (2)
            :     +- BatchScan project_lakehouse.silver.nyc_taxi_sample (1)
            +- BroadcastExchange HashedRelationBroadcastMode (3b)

=== [B] Lightning Engine Native Plan (Apache Gluten Substrait + Meta Velox C++) ===
VeloxColumnarToRow (9)
+- ^ HashAggregateExecTransformer (8)
   +- ^ InputIteratorTransformer (7)
      +- ColumnarExchange hashpartitioning(pickup_location_id#14, 200) (6)
         +- ^ FlushableHashAggregateExecTransformer (5)
            +- ^ ProjectExecTransformer (4)
               +- ^ ShuffledHashJoinExecTransformer Inner BuildRight (3)
                  :- ^ FilterExecTransformer (2)
                  :  +- ^ NativeFileScan parquet project_lakehouse.silver.nyc_taxi_sample (1)
                  +- ^ InputIteratorTransformer (2b)
```

#### How to Read the Gluten / Velox Physical Plan Markers
1. **`^` Prefix and `*ExecTransformer` Suffix:**
   Every operator prefixed with `^` and ending in `ExecTransformer` (`NativeFileScan`, `FilterExecTransformer`, `ProjectExecTransformer`, `ShuffledHashJoinExecTransformer`, `FlushableHashAggregateExecTransformer`, `HashAggregateExecTransformer`) is compiled by **Apache Gluten** into a Substrait protobuf plan node and executed inside **Meta Velox** C++ SIMD vector kernels.
2. **`ColumnarExchange` Instead of Row `Exchange`:**
   Instead of serializing row-oriented `UnsafeRow` records during shuffle map writes, Gluten uses `ColumnarExchange` to compress Arrow columnar buffers directly in off-heap C++ memory (using `LZ4` or `ZSTD`) before writing shuffle block files.
3. **Single Terminal `VeloxColumnarToRow` at the Root:**
   Notice that `VeloxColumnarToRow` appears **only once** at node `(9)` (the final output boundary returning rows to the Spark driver or downstream writer). When `VeloxColumnarToRow` and `RowToVeloxColumnar` appear repeatedly in the middle of a plan, it indicates a fallback operator (such as a row-oriented UDF) breaking vectorization.

### 6.6 Building Portable `venv-pack` Archives & Submitting DWS Flex Start Serverless Batches (`03.3`)

When deploying custom Python packages or editable workshop modules (`spark_ml_lab`) to Dataproc Serverless Batches or C4A Axion clusters without rebuilding container images on every commit, `infra/build_venv_archive.py` packages an isolated virtual environment into a reproducible `.tar.gz` archive uploaded to `gs://my-project-id-spark-staging/envs/spark_ml_venv.tar.gz`:

```python
from typing import Any
from spark_ml_lab.config import LabConfig


def build_dws_flex_start_batch_payload(
    cfg: LabConfig,
    main_python_uri: str,
    batch_id: str,
    *,
    runtime_version: str = "2.3",
    enable_lightning_nqe: bool = True,
    autotune_scenarios: list[str] | None = None,
) -> dict[str, Any]:
    """Construct a Dataproc Serverless Batch request combining Lightning Engine, venv-pack, Autotuning & DWS."""
    props: dict[str, str] = {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.executor.instances": "2",
        "spark.executor.cores": "4",
        "spark.driver.cores": "4",
        "spark.driver.memory": "8g",
        "spark.executor.memory": "8g",
    }

    if enable_lightning_nqe and runtime_version == "2.3":
        props["spark.dataproc.engine"] = "lightningEngine"
        props["spark.dataproc.lightningEngine.runtime"] = "native"
        props["spark.memory.offHeap.enabled"] = "true"
        props["spark.memory.offHeap.size"] = "6g"

    # Attach pre-built venv-pack archive if configured in LabConfig
    archives: list[str] = []
    if cfg.venv_archive_gcs_uri:
        archives.append(f"{cfg.venv_archive_gcs_uri}#environment")
        props["spark.pyspark.python"] = "./environment/bin/python"
        props["spark.pyspark.driver.python"] = "./environment/bin/python"

    payload: dict[str, Any] = {
        "name": f"projects/{cfg.project_id}/locations/{cfg.location}/batches/{batch_id}",
        "pysparkBatch": {
            "mainPythonFileUri": main_python_uri,
            "archiveUris": archives,
        },
        "runtimeConfig": {
            "version": runtime_version,
            "properties": props,
            "autotuningConfig": {
                "scenarios": autotune_scenarios
                or ["SCALING", "BROADCAST_HASH_JOIN", "MEMORY"],
            },
        },
        "environmentConfig": {
            "executionConfig": {
                "subnetworkUri": cfg.subnetwork_uri,
                "stagingBucket": cfg.staging_bucket,
                "ttl": "3600s",
            },
        },
    }
    if cfg.spark_service_account:
        payload["environmentConfig"]["executionConfig"]["serviceAccount"] = (
            cfg.spark_service_account
        )
    return payload
```

### 6.7 Automated Qualification & TCO Modeling with `run-nqe-tool` (`03.1` & `03.3`)

Before migrating hundreds of scheduled Spark ETL and feature engineering jobs to Lightning Engine or C4A Axion ARM, engineering teams need a deterministic way to rank jobs by expected dollar savings. The helper below models the qualification metrics produced by `run-nqe-tool` over Spark event log stage metrics:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class NqeQualificationReport:
    """Structured qualification summary modeling Google Cloud run-nqe-tool analysis."""

    app_name: str
    total_stage_time_sec: float
    velox_supported_time_sec: float
    baseline_dcu_hours: float
    dcu_rate_usd: float = 0.06

    @property
    def supported_ratio(self) -> float:
        if self.total_stage_time_sec <= 0:
            return 0.0
        return min(1.0, self.velox_supported_time_sec / self.total_stage_time_sec)

    @property
    def estimated_speedup_factor(self) -> float:
        # Amdahl's Law with empirical 3.1x Velox C++ operator acceleration
        velox_accel = 3.1
        unsupported_frac = 1.0 - self.supported_ratio
        supported_frac = self.supported_ratio
        return 1.0 / (unsupported_frac + (supported_frac / velox_accel))

    @property
    def estimated_cost_savings_pct(self) -> float:
        return (1.0 - (1.0 / self.estimated_speedup_factor)) * 100.0


def evaluate_workload_portfolio(
    workloads: list[NqeQualificationReport],
) -> list[dict[str, object]]:
    """Rank candidate Spark workloads by Amdahl speedup and projected FinOps savings."""
    ranked: list[dict[str, object]] = []
    for w in workloads:
        base_cost = w.baseline_dcu_hours * w.dcu_rate_usd
        proj_cost = base_cost / w.estimated_speedup_factor
        ranked.append({
            "app_name": w.app_name,
            "supported_ratio_pct": round(w.supported_ratio * 100.0, 1),
            "amdahl_speedup_x": round(w.estimated_speedup_factor, 2),
            "baseline_cost_usd": round(base_cost, 2),
            "projected_cost_usd": round(proj_cost, 2),
            "savings_pct": round(w.estimated_cost_savings_pct, 1),
        })
    return sorted(ranked, key=lambda item: float(item["savings_pct"]), reverse=True)
```

### 6.8 Module `03` Lightning Engine, AQE & FinOps Property Reference Matrix

The table below provides a complete production copy-paste reference for all Spark properties tuned across Lessons `03.1`, `03.2`, and `03.3`:

| Property Key | Recommended Value | Component | Production Purpose |
| :--- | :--- | :--- | :--- |
| `spark.dataproc.engine` | `lightningEngine` | Lightning Engine | Activates Google Cloud Managed Spark Lightning Engine tier. |
| `spark.dataproc.lightningEngine.runtime` | `native` | Gluten + Velox | Enables native C++ SIMD vectorized execution on Serverless `2.3` Premium & GCE `3.0.2+`. |
| `spark.memory.offHeap.enabled` | `true` | `UnifiedMemoryManager` | Enables off-heap memory pool required by Meta Velox Arrow columnar vectors. |
| `spark.memory.offHeap.size` | `6g` (40%–50% of container) | `UnifiedMemoryManager` | Reserves dedicated off-heap RAM for native hash tables, sorts, and Parquet scanners. |
| `spark.sql.adaptive.enabled` | `true` | Catalyst AQE | Enables runtime re-optimization at every shuffle stage boundary. |
| `spark.sql.adaptive.coalescePartitions.enabled` | `true` | Catalyst AQE | Merges small post-shuffle partitions up to `advisoryPartitionSizeInBytes`. |
| `spark.sql.adaptive.skewJoin.enabled` | `true` | Catalyst AQE | Automatically detects and splits skewed join partitions via `OptimizeSkewedJoin`. |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` | `3.0` to `5.0` | Catalyst AQE | Multiplier $\alpha$ over median partition size $M_{\text{med}}$ for flagging skew. |
| `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` | `33554432` ($32\text{ MB}$) to `67108864` ($64\text{ MB}$) | Catalyst AQE | Minimum absolute byte floor $T_{\min}$ before a partition can be split for skew. |
| `spark.sql.sources.v2.bucketing.enabled` | `true` | Iceberg SPJ | Enables Storage-Partitioned Joins on co-bucketed BigLake Iceberg tables. |
| `spark.sql.sources.v2.bucketing.pushPartValues.enabled` | `true` | Iceberg SPJ | Pushes partition bucket keys directly into the V2 scan planner to avoid shuffles. |
| `spark.sql.iceberg.planning.preserve-data-grouping` | `true` | Iceberg SPJ | Instructs the Iceberg scan planner to group data files by bucket key per task. |
| `spark.pyspark.python` | `./environment/bin/python` | `venv-pack` | Points executors to the unpacked `#environment` archive shipped via `archiveUris`. |
