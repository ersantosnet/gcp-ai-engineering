# Lesson 03.1 — Lightning Engine, Native Query Execution (Gluten + Velox) & `run-nqe-tool` Qualification

> **Module 03 · Lightning Engine, Native Query Execution, AQE Skew Mitigation & Axion/DWS FinOps**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `2.3` (`dataproc.tier=premium`, `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`) and Dataproc on Compute Engine `2.3.3+` / `3.0.2+`
> **Lakehouse Assets:** `` `nyc_taxi_iceberg`.public_data.nyc_taxicab ``, `` `project_lakehouse`.silver.nyc_taxi_sample ``, and `` `project_lakehouse`.gold.customer_order_features ``

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Configure **Google Cloud Lightning Engine** and **Native Query Execution (NQE)** on Managed Service for Apache Spark Serverless Runtime `2.3` (`dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, `spark.dataproc.lightningEngine.runtime="native"`) and compare its deployment model against Dataproc on Compute Engine `2.3.3+` and `3.0.2+`.
2. Explain how **Apache Gluten** (Substrait physical plan translator) and **Meta Velox** (C++ SIMD columnar execution engine) offload Parquet/Iceberg scans, hash aggregations, filters, projections, and hash joins from the JVM while avoiding costly JNI `ColumnarToRow` / `RowToColumnar` transitions.
3. Run offline workload qualification over Spark History Server event logs using **`run-nqe-tool`** and interpret its two primary diagnostic outputs: `AppsRecommendedForBoost.tsv` and `UnsupportedOperators.tsv`.
4. Diagnose configuration errors such as attempting to launch Serverless Lightning Engine NQE on the `standard` compute tier or passing deprecated/invalid runtime property keys.

## 2. Architecture: Catalyst → Substrait → Apache Gluten → Meta Velox C++ SIMD

The diagram below traces how a Spark SQL / `pyspark.ml` feature preparation plan is compiled by Catalyst, validated by Apache Gluten, and executed natively in C++ by Meta Velox inside Lightning Engine.

```mermaid
flowchart LR
    subgraph Client["Spark Connect Client (spark_ml_lab)"]
        DF["PySpark DataFrame / Feature Plan<br/>(Iceberg Scan -> Filter -> HashJoin -> Aggregate)"]
    end

    subgraph Driver["Managed Spark 2.3 Premium Driver (Lightning Engine)"]
        Catalyst["Catalyst Optimizer & AQE<br/>Logical -> Physical Plan"]
        Gluten["Apache Gluten Plugin<br/>Operator Offload Validation & Substrait Serialization"]
        Fallback["JVM Fallback Guard<br/>(RowToColumnar / ColumnarToRow transitions)"]
        Catalyst --> Gluten
        Gluten --> Fallback
    end

    subgraph Executor["Native C++ Executor (spark.dataproc.lightningEngine.runtime=native)"]
        Velox["Meta Velox C++ Engine<br/>AVX-512 / NEON SIMD Vectorized Batches<br/>+ Off-Heap Arena Memory & Cache-Conscious Hash Tables"]
    end

    subgraph Qual["Offline Event Log Qualification (run-nqe-tool)"]
        Logs["Spark Event Logs (GCS)"]
        Rec["AppsRecommendedForBoost.tsv<br/>(% Supported Stage Time & Estimated Speedup)"]
        Unsup["UnsupportedOperators.tsv<br/>(Blackbox Python UDFs / Unsupported Expressions)"]
        Logs --> Rec
        Logs --> Unsup
    end

    DF --> Catalyst
    Gluten --> Velox
    Velox --> Logs
```

## 3. Managed Spark Lightning Engine & Native Query Execution Configuration Matrix

Google Cloud provides two primary deployment targets for Lightning Engine and Native Query Execution:

| Dimension | Managed Spark Serverless Runtime `2.3` | Dataproc on Compute Engine `2.3.3+` or `3.0.2+` |
| :--- | :--- | :--- |
| **Compute Tier Requirement** | **Premium Tier mandatory** (`dataproc.tier=premium`) | Standard or Enterprise GCE clusters (`enable-lightning-engine` / NQE properties) |
| **Engine Property** | `spark.dataproc.engine=lightningEngine` | `spark.dataproc.engine=lightningEngine` |
| **Native Vector Runtime Property** | `spark.dataproc.lightningEngine.runtime=native` | `spark.dataproc.lightningEngine.runtime=native` |
| **Default Spark / Python Stack** | Apache Spark `3.5.x` + Lightning Engine C++ Native Runtime, Python `3.11` | Apache Spark `4.0+` (`3.0.2+` image) or `3.5.x` (`2.3.3+` image) |
| **Primary Workload Fit** | Serverless interactive sessions (`ManagedSparkSession`) and ephemeral batch feature pipelines (`submit_serverless_batch`) | Long-running dedicated clusters or custom hardware shapes |

> [!IMPORTANT]
> **Exact Property Contract (`spark.dataproc.lightningEngine.runtime=native`):**
> Although the native C++ execution layer uses Apache Gluten and Meta Velox internally, the only valid value for `spark.dataproc.lightningEngine.runtime` is `"native"` (or `"default"` for JVM execution). Never set `spark.dataproc.lightningEngine.runtime` to the name of the C++ library, and never use the deprecated property key `spark.dataproc.runtimeEngine`. In `spark_ml_lab`, passing `runtime_version="2.3"` and `enable_lightning_nqe=True` automatically enforces `dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, and `spark.dataproc.lightningEngine.runtime="native"`.

## 🧠 Intuition First

### Vectorized C++ SIMD Offload vs. JNI Row Transitions
- **What it does:** Executes supported SQL scans, filters, joins, and aggregations inside Meta Velox C++ SIMD vector batches over Arrow memory instead of JVM row loops, paying a copy penalty only when an unsupported operator forces a fallback.
- **Why you care:** Keeping stages inside contiguous columnar batches cuts SQL feature-engineering wall time by `2x`–`3x`, whereas mid-plan fallbacks trigger repeated `ColumnarToRow` and `RowToColumnar` conversions that make NQE slower than standard JVM execution.
- **Knob to turn:** Set `dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, and `spark.dataproc.lightningEngine.runtime="native"` on Serverless Runtime **`2.3`** (or Dataproc on Compute Engine **`2.3.3+`** / **`3.0.2+`**; Serverless `3.0` does not support NQE). Watch three production fallback and compatibility rules:
  1. **Spark 4.x default ANSI mode falls back:** `spark.sql.ansi.enabled=true` is on by default in Spark 4.x (`3.0.2+` Compute Engine) and **falls back** from NQE to the Spark JVM because strict ANSI overflow/cast exceptions differ from Velox defaults; test with `spark.sql.ansi.enabled=false` when qualifying NQE speedups if strict ANSI traps are not required.
  2. **Workloads not recommended for NQE:** Custom **UDFs** (`@F.udf` / Hive `GenericUDF`), **RDD** transformations, and **most Spark ML libraries** (`pyspark.ml` iterative JVM solvers) are **not recommended** because they bypass Substrait or execute outside native SQL operators.
  3. **GPU accelerators fail:** **NQE jobs on GPU accelerators fail**; run CPU NQE feature pipelines separately from NVIDIA L4 GPU training batches.
- **Formula:**
  $$T_{\text{NQE}} = (1 - f_{\text{offload}}) T_{\text{JVM}} + \frac{f_{\text{offload}} T_{\text{JVM}}}{S_{\text{SIMD}}} + N_{\text{transitions}} \cdot C_{\text{JNI}}$$
- **Python intuition:**
  ```python
  def estimate_nqe_seconds(t_jvm: float, f_offload: float, n_transitions: int, s_simd: float = 3.2, c_jni: float = 6.0) -> float:
      return (1.0 - f_offload) * t_jvm + (f_offload * t_jvm) / s_simd + n_transitions * c_jni
  ```
- **Worked example:** Starting from a `100.0 s` JVM baseline (`s_simd = 3.2`, `c_jni = 6.0 s` per boundary crossing), replacing `8` interleaved row Python UDFs with native `pyspark.sql.functions` expressions flips a **`0.88x` regression (`113.63 s`)** into a **`2.72x` speedup (`36.75 s`)** in the table below.
- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Latency anatomy and roofline (`17/01`)](../../../../learning/17-inference-optimization-and-serving/01_latency_anatomy_and_roofline.ipynb) · [Folder 00 README](../../../../learning/00-math-for-ai/README.md)

| Workload Scenario | Offloaded Share `f_offload` | JNI Crossings `N_transitions` | Native Runtime `T_NQE` | Effective Speedup |
| :--- | :---: | :---: | :--- | :---: |
| **1. Pure Native SQL & Feature Expressions** | `0.92` | `0` | `8.00 + 28.75 + 0.00 = 36.75 s` | **`2.72x`** |
| **2. End-of-Plan Arrow Batch UDF (`predict_batch_udf`)** | `0.85` | `1` | `15.00 + 26.56 + 6.00 = 47.56 s` | **`2.10x`** |
| **3. Interleaved Row Python UDFs (Thrashing)** | `0.50` | `8` | `50.00 + 15.63 + 48.00 = 113.63 s` | **`0.88x` (Regression)** |

## 5. Offline Workload Qualification with `run-nqe-tool`

Before migrating production Serverless batches or clusters to Lightning Engine NQE, run the qualification tool (`run-nqe-tool`) against your GCS Spark event logs directory:

```bash
# Run the Managed Spark NQE qualification tool over historical Spark event logs
run-nqe-tool \
  --event-log-dir="gs://my-project-id-spark-staging/event-logs/" \
  --output-dir="gs://my-project-id-spark-staging/nqe-qualification-report/"
```

### Interpreting `AppsRecommendedForBoost.tsv` & `UnsupportedOperators.tsv`
1. **`AppsRecommendedForBoost.tsv`:** Lists every analyzed Spark `application_id` ranked by `supported_sql_duration_pct` and `estimated_gpu_or_nqe_speedup`. Workloads with `supported_sql_duration_pct >= 70%` and low JNI transition density are top candidates for `spark.dataproc.lightningEngine.runtime=native`.
2. **`UnsupportedOperators.tsv`:** Pinpoints the exact physical plan nodes (`BatchEvalPython`, custom Hive `GenericUDF`, unsupported complex types, or file formats) that forced a fallback to the JVM, allowing engineers to refactor those expressions before enabling `enable_lightning_nqe=True`.

## 6. Official Documentation References

- [Google Cloud Managed Service for Apache Spark — Lightning Engine Overview](https://docs.cloud.google.com/dataproc-serverless/docs/guides/lightning-engine-serverless)
- [Dataproc on Compute Engine — Lightning Engine & Native Query Execution](https://docs.cloud.google.com/dataproc/docs/guides/lightning-engine)
- [Qualifying Workloads for Native Query Execution with `run-nqe-tool`](https://docs.cloud.google.com/dataproc-serverless/docs/guides/run-nqe-tool)
- [Managed Service for Apache Spark Service Tiers (`standard` vs `premium`)](https://docs.cloud.google.com/dataproc-serverless/docs/concepts/tiers)
- [Apache Spark 4.x SQL Performance Tuning Guide](https://spark.apache.org/docs/latest/sql-performance-tuning.html)

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`03.1_lightning_engine_velox_and_nqe_qualification.ipynb`](03.1_lightning_engine_velox_and_nqe_qualification.ipynb) | 5-badge, 8-stage interactive cloud notebook with Stage 5 NQE tier/property Break-It and sanitized outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script (`runtime_version="2.3"`, `enable_lightning_nqe=True`, `AppsRecommendedForBoost.tsv` parser) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.1_lightning_engine_velox_and_nqe_qualification/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for Lightning Engine NQE config and `run-nqe-tool` qualification ranking | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.1_lightning_engine_velox_and_nqe_qualification/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.1_lightning_engine_velox_and_nqe_qualification/solution.py --dry-run` |

## 8. Native C++ Operator Coverage Matrix (Apache Gluten + Meta Velox)

Understanding which Catalyst physical operators execute natively inside the C++ vector engine vs. falling back to the JVM allows engineers to design pipelines with zero mid-plan JNI transitions:

| Catalyst Physical Operator | Native C++ Offload Node | Vectorization Mechanism | Fallback Trigger to Avoid |
| :--- | :--- | :--- | :--- |
| `FileSourceScanExec` (Parquet / ORC / Iceberg) | `NativeFileScan` | SIMD dictionary & RLE bit-unpacking directly into Arrow vectors | Unregistered legacy `InputFormat` or row-based CSV without native reader |
| `FilterExec` & `ProjectExec` | `FilterProject` | Fused SIMD predicate bitmask evaluation and vector projection | Interleaved row-based Python UDF (`@F.udf`) inside `select` or `filter` |
| `HashAggregateExec` | `HashAggregation` | Cache-conscious C++ flat hash table with vectorized partial/final merge | Custom Java/Scala `UDAF` without native expression mapping |
| `BroadcastHashJoinExec` | `HashBuild` + `HashProbe` | Zero-copy native broadcast hash table probe across task threads | Non-equi `BroadcastNestedLoopJoin` with opaque UDF predicates |
| `SortMergeJoinExec` & `ShuffledHashJoinExec` | `MergeJoin` / `HashProbe` | Columnar hash-partitioned exchange and vectorized key comparison | Unhandled custom `BinaryType` collation comparators |
| `WindowExec` | `Window` | Vectorized partition framing (`ROW_NUMBER`, `RANK`, `LAG`, `SUM`) | Python `applyInPandas` window wrapper inside an inner join loop |

## 9. Stage 5 Break-It Playbook & Qualification Checklist

### 9.1 Stage 5 Break-It: Catching Invalid Tier, Runtime & Property Combinations
In `spark_ml_lab.sessions.build_spark_properties`, enabling `enable_lightning_nqe=True` enforces strict fail-fast contracts before any RPC is dispatched to the Dataproc control plane:

1. **Serverless Runtime Version Contract (`runtime_version == "2.3"`):**
   - On Managed Service for Apache Spark (Serverless), Native Query Execution (NQE) is supported on Serverless Runtime **`2.3`** (`dataproc.tier="premium"`), while Dataproc on Compute Engine supports NQE on **`2.3.3+`** and **`3.0.2+`** images.
   - Passing `runtime_version="3.0"` (or any unsupported runtime) with `enable_lightning_nqe=True` raises a descriptive `ValueError` before job submission.
2. **Standard-Tier Rejection & GPU Accelerator Incompatibility:**
   - Overriding `dataproc.tier="standard"` when `enable_lightning_nqe=True` raises `ValueError` immediately because Serverless NQE requires `dataproc.tier="premium"`.
   - On Google Cloud, **NQE jobs on GPU accelerators fail**; never attach NVIDIA L4 GPUs (`enable_l4_gpu=True`) to a `spark.dataproc.lightningEngine.runtime="native"` workload.
3. **Canonical Property Naming:**
   - Always configure `dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, and `spark.dataproc.lightningEngine.runtime="native"`.
   - Never pass deprecated keys (`spark.dataproc.runtimeEngine`) or non-canonical values for `spark.dataproc.lightningEngine.runtime`.

### 9.2 Step-by-Step Production Migration Checklist
1. **Collect Event Logs:** Enable Spark event logging (`spark.eventLog.enabled=true`) to a regional GCS staging prefix over representative production batch runs.
2. **Run `run-nqe-tool`:** Execute `run-nqe-tool` against the event log directory and sort `AppsRecommendedForBoost.tsv` by descending `supported_sql_duration_pct` and `estimated_gpu_or_nqe_speedup`.
3. **Audit `UnsupportedOperators.tsv`:** Refactor any top-cost `BatchEvalPython` row UDFs into native `pyspark.sql.functions` expressions (`F.when`, `F.regexp_extract`, `F.transform`, `F.aggregate`).
4. **Canary on Runtime `2.3` (`premium`):** Launch a canary batch via `build_serverless_batch_spec(..., runtime_version="2.3", enable_lightning_nqe=True)` and compare total DCU-seconds and wall-clock duration against the baseline run.

## 10. Physical Plan Inspection & Pre-Submission Self-Check

### 10.1 Reading Native Plan Nodes in `df.explain("formatted")`
When running on Managed Spark `2.3` (`dataproc.tier="premium"`) with `spark.dataproc.engine="lightningEngine"` and `spark.dataproc.lightningEngine.runtime="native"`:
- Native offloaded stages appear as columnar C++ execution subtrees (`NativeFileScan`, `FilterProject`, `HashAggregation`, `HashBuild`, `HashProbe`) operating over off-heap Arrow vector batches.
- Boundary nodes (`ColumnarToRow`, `RowToColumnar`) appear only at the terminal driver `CollectLimit` action or around non-offloaded operators.
- Keeping intermediate `ColumnarToRow` count at `0` across scan $\to$ filter $\to$ join $\to$ aggregate pipelines maximizes SIMD vector register throughput and keeps JVM heap pressure low.

### 10.2 Pre-Submission Self-Check for Lesson `03.1`
- [ ] `build_spark_properties` and `build_serverless_batch_spec` use `runtime_version="2.3"` and `enable_lightning_nqe=True`.
- [ ] Resulting Spark properties include `dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, and `spark.dataproc.lightningEngine.runtime="native"`.
- [ ] `AppsRecommendedForBoost.tsv` output from `run-nqe-tool` is parsed and ranked by `supported_sql_duration_pct` and `estimated_gpu_or_nqe_speedup`.
- [ ] Stage 5 Break-It catches invalid runtime version (`"3.0"` with `enable_lightning_nqe=True`) and invalid runtime property values fail-fast.
- [ ] All remote sessions are cleaned up via `teardown_owner("03_1_lightning_engine_nqe")`.
