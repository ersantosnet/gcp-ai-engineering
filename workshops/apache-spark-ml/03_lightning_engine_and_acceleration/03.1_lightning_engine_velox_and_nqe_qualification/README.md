# Lesson 03.1 — Lightning Engine, Native Query Execution (Gluten + Velox) & `run-nqe-tool` Qualification

> **Module 03 · Lightning Engine, Native Query Execution, AQE Skew Mitigation & Axion/DWS FinOps**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `2.3` (`dataproc.tier=premium`, `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`) and Dataproc on Compute Engine `3.0.2+`
> **Lakehouse Assets:** `` `nyc_taxi_iceberg`.public_data.nyc_taxicab ``, `` `project_lakehouse`.silver.nyc_taxi_sample ``, and `` `project_lakehouse`.gold.customer_order_features ``

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Configure **Google Cloud Lightning Engine** and **Native Query Execution (NQE)** on Managed Service for Apache Spark Serverless Runtime `2.3` (`dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, `spark.dataproc.lightningEngine.runtime="native"`) and compare its deployment model against Dataproc on Compute Engine `3.0.2+`.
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

| Dimension | Managed Spark Serverless Runtime `2.3` | Dataproc on Compute Engine `3.0.2+` (and `2.2` / `2.3`) |
| :--- | :--- | :--- |
| **Compute Tier Requirement** | **Premium Tier mandatory** (`dataproc.tier=premium`) | Standard or Enterprise GCE clusters (`enable-lightning-engine` / NQE properties) |
| **Engine Property** | `spark.dataproc.engine=lightningEngine` | `spark.dataproc.engine=lightningEngine` |
| **Native Vector Runtime Property** | `spark.dataproc.lightningEngine.runtime=native` | `spark.dataproc.lightningEngine.runtime=native` |
| **Default Spark / Python Stack** | Apache Spark `3.5.x` + Lightning Engine C++ Native Runtime, Python `3.11` | Apache Spark `4.0+` (`3.0.2+` image) or `3.5.x` (`2.3` image) |
| **Primary Workload Fit** | Serverless interactive sessions (`ManagedSparkSession`) and ephemeral batch feature pipelines (`submit_serverless_batch`) | Long-running dedicated clusters or custom hardware shapes |

> [!IMPORTANT]
> **Exact Property Contract (`spark.dataproc.lightningEngine.runtime=native`):**
> Although the native C++ execution layer uses Apache Gluten and Meta Velox internally, the only valid value for `spark.dataproc.lightningEngine.runtime` is `"native"` (or `"default"` for JVM execution). Never set `spark.dataproc.lightningEngine.runtime` to the name of the C++ library, and never use the deprecated property key `spark.dataproc.runtimeEngine`. In `spark_ml_lab`, passing `runtime_version="2.3"` and `enable_lightning_nqe=True` automatically enforces `dataproc.tier="premium"`, `spark.dataproc.engine="lightningEngine"`, and `spark.dataproc.lightningEngine.runtime="native"`.

## 4. Mathematical Performance Model: SIMD Vectorization vs. JNI Row Transitions

Let $T_{\text{JVM}}$ denote the wall-clock execution time of a multi-stage SQL/feature pipeline on the standard JVM engine. Under Native Query Execution (`spark.dataproc.lightningEngine.runtime=native`), total execution time $T_{\text{NQE}}$ decomposes into:

$$T_{\text{NQE}} = (1 - f_{\text{offload}}) T_{\text{JVM}} + \frac{f_{\text{offload}} T_{\text{JVM}}}{S_{\text{SIMD}}} + N_{\text{transitions}} \cdot C_{\text{JNI}}(R, d)$$

where:
- $f_{\text{offload}} \in [0, 1]$ is the fraction of stage CPU time spent inside operators supported by Apache Gluten / Meta Velox (`NativeFileScan`, `FilterProject`, `HashAggregation`, `HashBuild`, `HashProbe`, `OrderBy`).
- $S_{\text{SIMD}} \in [2.2, 4.5]$ is the C++ SIMD and off-heap cache-locality speedup factor over JVM Volcano/WholeStageCodegen execution.
- $N_{\text{transitions}}$ is the number of `ColumnarToRow` and `RowToColumnar` boundary crossings caused by unsupported mid-plan operators (such as opaque row-based Python UDFs), each incurring serialization cost $C_{\text{JNI}}(R, d)$ proportional to row count $R$ and column count $d$.

### Worked Numerical Example (`3x3` Operator Offload Scenarios)
Suppose a feature aggregation job takes $T_{\text{JVM}} = 100\text{ s}$ with native speedup factor $S_{\text{SIMD}} = 3.2$ and per-transition JNI penalty $C_{\text{JNI}} = 6.0\text{ s}$:

| Scenario | Offloaded Fraction $f_{\text{offload}}$ | Boundary Crossings $N_{\text{transitions}}$ | Native Runtime $T_{\text{NQE}}$ Calculation | Effective Speedup $T_{\text{JVM}} / T_{\text{NQE}}$ |
| :--- | :---: | :---: | :--- | :---: |
| **1. Pure Native SQL & Feature Expressions** | $0.92$ | $0$ | $(1 - 0.92)(100) + \frac{92}{3.2} + 0 = 8.0 + 28.75 = 36.75\text{ s}$ | **$2.72\times$** |
| **2. End-of-Plan Arrow Batch UDF (`predict_batch_udf`)** | $0.85$ | $1$ | $(1 - 0.85)(100) + \frac{85}{3.2} + 1(6.0) = 15.0 + 26.56 + 6.0 = 47.56\text{ s}$ | **$2.10\times$** |
| **3. Interleaved Row Python UDFs (Thrashing)** | $0.50$ | $8$ | $(1 - 0.50)(100) + \frac{50}{3.2} + 8(6.0) = 50.0 + 15.63 + 48.0 = 113.63\text{ s}$ | **$0.88\times$ (Regression!)** |

**Engineering Takeaway:** Eliminating interleaved row-by-row Python UDFs in favor of native `pyspark.sql.functions` expressions flips Scenario 3 ($0.88\times$ regression) into Scenario 1 ($2.72\times$ acceleration).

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
   - On Managed Service for Apache Spark (Serverless), Native Query Execution (NQE) is supported on Serverless Runtime **`2.3`** (`dataproc.tier="premium"`).
   - Passing `runtime_version="3.0"` with `enable_lightning_nqe=True` raises a descriptive `ValueError` instructing the caller to select `runtime_version="2.3"` for Serverless NQE or use a Dataproc on Compute Engine `3.0.2+` cluster with `--Tier=premium`.
2. **Simultaneous NQE + L4 GPU Mutual Exclusion:**
   - Passing both `enable_lightning_nqe=True` and `enable_l4_gpu=True` on the same session or batch raises `ValueError: Cannot enable both Lightning Engine CPU NQE (2.3) and RAPIDS L4 GPU (2.2) simultaneously`.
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
