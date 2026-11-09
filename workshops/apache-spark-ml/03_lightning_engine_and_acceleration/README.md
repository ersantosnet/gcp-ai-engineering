# ⚡ Module 03 — Lightning Engine, Native Query Execution, AQE Skew Mitigation & Axion/DWS FinOps

> **Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering Workshop**
> **Cloud Runtimes:** Managed Service for Apache Spark Runtime `2.3` (`dataproc.tier=premium`, `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`), Runtime `3.0` (`Apache Spark 4.1.2`), and Dataproc on Compute Engine `3.0.2+`
> **Companion Reference Hubs:** [`../lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md`](../lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md) · [`../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md`](../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md) · [`../cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md`](../cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md) · [`../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md`](../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)

## 1. Module Overview & Architectural Philosophy

Large-scale ML feature engineering and batch scoring pipelines routinely spend 65%–85% of total wall-clock time inside relational scans, hash joins, window aggregations, and shuffle exchanges before a single gradient step executes. **Module 03** teaches you how to systematically eliminate the three dominant performance and cost bottlenecks in distributed Apache Spark on Google Cloud:

1. **CPU Instruction & JVM GC Bottlenecks (Lesson `03.1`):** Offload Catalyst physical operators (`FileSourceScanExec`, `FilterExec`, `ProjectExec`, `HashAggregateExec`, `ShuffledHashJoinExec`, `SortExec`) from row-oriented JVM bytecode to C++ SIMD vectorized execution using **Google Cloud Lightning Engine** (`spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`) backed by **Apache Gluten** and **Meta Velox**, and audit historical Spark event logs with `run-nqe-tool` (`AppsRecommendedForBoost.tsv` and `UnsupportedOperators.tsv`).
2. **Shuffle Stragglers & Zipfian Key Skew (Lesson `03.2`):** Combine **Adaptive Query Execution (AQE)** (`spark.sql.adaptive.enabled=true`, `coalescePartitions`, `skewJoin.enabled=true`), **Apache Iceberg Storage-Partitioned Joins (SPJ)** (`spark.sql.sources.v2.bucketing.enabled=true`), deterministic $N$-bucket key salting, and explicit `F.broadcast()` dimension joins to keep tail-task latency bounded within $1.5\times$ of median task duration.
3. **Compute Price-Performance, Dependency Cold-Start & Accelerator FinOps (Lesson `03.3`):** Deploy Serverless Spark batches onto **Google Axion ARM64 (`c4a-standard-*`)** processors, enable **Serverless Autotuning** (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`), ship hermetic pre-built Python environments to Cloud Storage via `venv-pack` (`#environment`), and schedule GPU/CPU batch capacity with **Dynamic Workload Scheduler (DWS) Flex Start** (`allocationTimeout="1800s"`, `spark.dataproc.executor.provisioning.mode="queue"`).

## 2. End-to-End Acceleration & FinOps Architecture

```mermaid
flowchart TB
    subgraph L031["Lesson 03.1 — Lightning Engine & Native Query Execution (NQE)"]
        EventLogs["Spark History Event Logs<br/>(gs://my-project-id-spark-staging/event-logs)"]
        NQETool["Offline Qualification CLI<br/>run-nqe-tool -> AppsRecommendedForBoost.tsv<br/>& UnsupportedOperators.tsv"]
        GlutenVelox["Managed Spark 2.3 Premium / GCE 3.0.2+<br/>spark.dataproc.engine=lightningEngine<br/>spark.dataproc.lightningEngine.runtime=native<br/>(Apache Gluten + Meta Velox C++ SIMD)"]
        EventLogs --> NQETool --> GlutenVelox
    end

    subgraph L032["Lesson 03.2 — AQE Skew Mitigation, Iceberg SPJ & Deterministic Salting"]
        AQE["Adaptive Query Execution (AQE)<br/>coalescePartitions + skewJoin.enabled<br/>(Sub-Partition Splitting)"]
        SPJ["Iceberg Storage-Partitioned Join (SPJ)<br/>v2.bucketing.enabled + pushPartValues"]
        Salt["Deterministic N-Bucket Key Salting<br/>F.pmod(F.hash(key), N) + Exploded Dim<br/>& Explicit F.broadcast()"]
        AQE --> SPJ --> Salt
    end

    subgraph L033["Lesson 03.3 — Axion ARM (c4a), Autotuning, venv-pack & DWS Flex Start FinOps"]
        Axion["Google Axion ARM64 Compute<br/>c4a-standard-4 / c4a-standard-8"]
        Autotune["Serverless Autotuning Engine<br/>(SCALING, BROADCAST_HASH_JOIN, MEMORY)"]
        VenvPack["Hermetic Dependency Archive<br/>venv-pack -> spark_ml_venv.tar.gz#environment"]
        DWS["DWS Flex Start Queue Provisioning<br/>allocationTimeout='1800s' + Bounded TTL"]
        Axion --> Autotune --> VenvPack --> DWS
    end

    L031 --> L032 --> L033
```

## 3. Lesson Curriculum & Navigation Matrix

Each lesson in Module 03 includes a `>= 165`-line engineering lecture `README.md`, a 5-badge 8-stage interactive `.ipynb` notebook with sanitized cloud outputs and a **Stage 5 — 💥 Break-It at Scale** forensic diagnostic, plus standalone `demo.py`, `exercise.py`, and `solution.py` scripts:

| Lesson | Title & Directory | Core Google Cloud & Apache Spark Capabilities | Primary Datasets & Artifacts |
| :--- | :--- | :--- | :--- |
| **03.1** | [Lightning Engine, Gluten/Velox & NQE Qualification](./03.1_lightning_engine_velox_and_nqe_qualification/README.md) | Managed Spark `2.3` (`dataproc.tier=premium`), `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`, Dataproc on GCE `3.0.2+`, JNI columnar-to-row fallback diagnostics, and `run-nqe-tool` (`AppsRecommendedForBoost.tsv`, `UnsupportedOperators.tsv`) | [README.md](./03.1_lightning_engine_velox_and_nqe_qualification/README.md) · [Notebook](./03.1_lightning_engine_velox_and_nqe_qualification/03.1_lightning_engine_velox_and_nqe_qualification.ipynb) · [`demo.py`](./03.1_lightning_engine_velox_and_nqe_qualification/demo.py) · [`exercise.py`](./03.1_lightning_engine_velox_and_nqe_qualification/exercise.py) · [`solution.py`](./03.1_lightning_engine_velox_and_nqe_qualification/solution.py) |
| **03.2** | [AQE Skew Mitigation, Iceberg SPJ & Shuffle Tuning](./03.2_aqe_skew_mitigation_and_shuffle_tuning/README.md) | AQE `coalescePartitions` & `skewJoin` (`skewedPartitionFactor`, `skewedPartitionThresholdInBytes`), Iceberg Storage-Partitioned Joins (SPJ), deterministic $N$-bucket key salting on Zipfian keys (`PULocationID=237`), and `F.broadcast()` | [README.md](./03.2_aqe_skew_mitigation_and_shuffle_tuning/README.md) · [Notebook](./03.2_aqe_skew_mitigation_and_shuffle_tuning/03.2_aqe_skew_mitigation_and_shuffle_tuning.ipynb) · [`demo.py`](./03.2_aqe_skew_mitigation_and_shuffle_tuning/demo.py) · [`exercise.py`](./03.2_aqe_skew_mitigation_and_shuffle_tuning/exercise.py) · [`solution.py`](./03.2_aqe_skew_mitigation_and_shuffle_tuning/solution.py) |
| **03.3** | [Axion ARM (`c4a`), Autotuning, `venv-pack` & Spark FinOps](./03.3_axion_arm_autotuning_and_spark_finops/README.md) | Google Axion ARM64 (`c4a-standard-4`, `c4a-standard-8`), Serverless Autotuning (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`), `venv-pack` archive distribution (`#environment`), and DWS Flex Start (`allocationTimeout="1800s"`, `provisioning.mode="queue"`) | [README.md](./03.3_axion_arm_autotuning_and_spark_finops/README.md) · [Notebook](./03.3_axion_arm_autotuning_and_spark_finops/03.3_axion_arm_autotuning_and_spark_finops.ipynb) · [`demo.py`](./03.3_axion_arm_autotuning_and_spark_finops/demo.py) · [`exercise.py`](./03.3_axion_arm_autotuning_and_spark_finops/exercise.py) · [`solution.py`](./03.3_axion_arm_autotuning_and_spark_finops/solution.py) |

## 4. Production Configuration Quick-Reference

| Optimization Layer | Canonical Property / API Key | Required Value | Guardrail / Common Pitfall |
| :--- | :--- | :--- | :--- |
| **Lightning Engine Tier** | `dataproc.tier` | `premium` | Lightning Engine NQE on Serverless `2.3` requires `premium` tier (`standard` tier is rejected) |
| **Lightning Engine Toggle** | `spark.dataproc.engine` | `lightningEngine` | Do not use deprecated `spark.dataproc.runtimeEngine` |
| **Native C++ Vector Runtime** | `spark.dataproc.lightningEngine.runtime` | `native` | Must be `"native"` (setting the runtime property to the underlying C++ library name is invalid) |
| **AQE Skew Join Splitting** | `spark.sql.adaptive.skewJoin.enabled` | `true` | Pair with `coalescePartitions.enabled=true` and deterministic salting for extreme pre-aggregation skew |
| **Iceberg SPJ Pushdown** | `spark.sql.sources.v2.bucketing.enabled` | `true` | Enable alongside `spark.sql.sources.v2.bucketing.pushPartValues.enabled=true` |
| **Google Axion ARM64** | `spark.dataproc.executor.machineType` | `c4a-standard-8` | Ensure `venv-pack` wheels match executor CPU architecture (`aarch64` vs `x86_64`) |
| **DWS Flex Start Timeout** | `spark.dataproc.executor.provisioning.allocationTimeout` | `1800s` | Must carry suffix `s` within `[60s, 7200s]` alongside `provisioning.mode="queue"` |

## 5. Module Verification Commands

```bash
# Run offline dry-run verification across all 3 Module 03 lessons
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.1_lightning_engine_velox_and_nqe_qualification/demo.py --dry-run
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/demo.py --dry-run
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.3_axion_arm_autotuning_and_spark_finops/demo.py --dry-run

# Validate notebooks, Markdown, and links across Module 03
python3 tools/check_notebooks.py --require-executed workshops/apache-spark-ml/03_lightning_engine_and_acceleration
python3 tools/check_markdown.py workshops/apache-spark-ml/03_lightning_engine_and_acceleration
python3 tools/check_links.py workshops/apache-spark-ml/03_lightning_engine_and_acceleration
```

## 6. Module 03 Architecture Decision Matrix

When tuning a production Managed Spark pipeline on Google Cloud, apply the Module 03 optimization layers in order of highest leverage per engineering hour:

| Bottleneck Symptom in Spark UI / Cloud Monitoring | Primary Root Cause | Module 03 Lesson & Remediation |
| :--- | :--- | :--- |
| High CPU time spent in `WholeStageCodegen` JVM stages (`HashAggregate`, `Project`, `Filter`, `SortMergeJoin`) | Row-by-row JVM iterator overhead and JVM garbage collection pause latency | **Lesson 03.1:** Qualify with `run-nqe-tool` (`AppsRecommendedForBoost.tsv`) and enable Lightning Engine NQE (`dataproc.tier=premium`, `spark.dataproc.engine=lightningEngine`, `spark.dataproc.lightningEngine.runtime=native`) on Runtime `2.3` |
| Native C++ execution shows minimal speedup or regression despite `lightningEngine` enabled | Frequent `ColumnarToRow` / `RowToColumnar` JNI transitions caused by interleaved row-based Python UDFs | **Lesson 03.1:** Replace row Python UDFs with native `pyspark.sql.functions` expressions or consolidate Python inference into a single end-of-plan Arrow batch stage |
| 199 of 200 shuffle tasks finish in 5s while 1 straggler task runs for 15+ minutes and spills to disk | Zipfian key skew (`PULocationID = 237`) exceeding single-partition memory during join or aggregation | **Lesson 03.2:** Enable AQE `skewJoin` (`skewedPartitionFactor=3.0`), enable Iceberg SPJ (`v2.bucketing.enabled=true`), and apply deterministic $N$-bucket key salting (`F.pmod(F.hash(...), N)`) with `F.broadcast()` |
| Two large BigLake Iceberg tables reshuffle hundreds of GBs despite identical bucket/day partitioning | DataSourceV2 Storage-Partitioned Join (SPJ) pushdown is disabled by default | **Lesson 03.2:** Set `spark.sql.sources.v2.bucketing.enabled=true` and `spark.sql.sources.v2.bucketing.pushPartValues.enabled=true` |
| High batch DCU cost, 3-minute PyPI startup overhead, or quota contention on peak batch schedules | Over-provisioned x86 executors, runtime `pip install`, and immediate on-demand capacity failures | **Lesson 03.3:** Migrate CPU batches to Google Axion ARM (`c4a-standard-8`), enable Serverless Autotuning (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`), mount a `venv-pack` archive (`#environment`), and enable DWS Flex Start (`allocationTimeout=1800s`) |

## 7. Stage 5 — 💥 Break-It at Scale Summary Across Module 03

Every lesson notebook in Module 03 includes a dedicated **Stage 5 — 💥 Break-It at Scale** cell that triggers, catches, and remediates a high-impact production misconfiguration:

1. **Lesson 03.1 Break-It:** Attempting to enable Lightning Engine NQE on unsupported Serverless runtime `"3.0"` or with an invalid runtime value (instead of `"2.3"` with `dataproc.tier="premium"` and `spark.dataproc.lightningEngine.runtime="native"`), demonstrating fail-fast preflight rejection in `spark_ml_lab.sessions.build_spark_properties`.
2. **Lesson 03.2 Break-It:** Passing a degenerate salt bucket factor (`num_salt_buckets=1`) or disabling broadcast joins (`autoBroadcastJoinThreshold=-1`) on a $13.97\times$ skewed key distribution, quantifying the straggler partition blow-up and fail-fast validation.
3. **Lesson 03.3 Break-It:** Passing a unitless DWS timeout (`dws_allocation_timeout="1800"` missing the `'s'` suffix) or a raw `.whl` path to `venv_archive_gcs_uri` instead of a `.tar.gz` `venv-pack` archive, catching both contract violations before submitting the Dataproc Batch RPC.

## 8. Official Google Cloud & Ecosystem Documentation

- [Managed Service for Apache Spark — Lightning Engine Overview](https://docs.cloud.google.com/dataproc-serverless/docs/guides/lightning-engine-serverless)
- [Qualifying Workloads for Native Query Execution (`run-nqe-tool`)](https://docs.cloud.google.com/dataproc-serverless/docs/guides/run-nqe-tool)
- [Managed Service for Apache Spark — Autotuning Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/autotuning)
- [Google Axion ARM (`C4A`) Virtual Machines on Compute Engine](https://docs.cloud.google.com/compute/docs/general-purpose-machines#c4a_series)
- [Apache Spark 4.x SQL Performance Tuning & Adaptive Query Execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Apache Iceberg Spark Configuration & Storage-Partitioned Joins](https://iceberg.apache.org/docs/latest/spark-configuration/)

## 9. Module 03 Pre-Flight & Cost Hygiene Checklist

- [ ] **Step-0 ADC & Project Preflight:** Every script and notebook validates Application Default Credentials and writable `project_lakehouse` access via `verify_gcp_preflight()` before creating sessions or batch specs.
- [ ] **Runtime Version Alignment:** Lesson `03.1` pins `runtime_version="2.3"` (`dataproc.tier="premium"`) for Serverless Lightning Engine NQE, whereas Lessons `03.2` and `03.3` target Serverless Runtime `"3.0"` (Apache Spark 4.x).
- [ ] **Deterministic Compute Teardown:** Every notebook and live script execution wraps session usage in `try / finally` and calls `teardown_owner(OWNER_TAG)` so zero orphaned Serverless sessions remain active.
- [ ] **Sanitized Committed Outputs:** All committed notebook outputs sanitize real project IDs to `my-project-id` and bucket URIs to `gs://my-project-id-spark-ml-staging` via `spark_ml_lab.sanitizer`.
