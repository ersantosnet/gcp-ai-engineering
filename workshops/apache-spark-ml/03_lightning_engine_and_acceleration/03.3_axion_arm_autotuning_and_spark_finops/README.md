# Lesson 03.3 — Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack` & DWS Flex Start Spark FinOps

> **Module 03 · Lightning Engine, Native Query Execution, AQE Skew Mitigation & Axion/DWS FinOps**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `3.0` (`c4a-standard-4` / `c4a-standard-8` Google Axion ARM64, Serverless Autotuning, `venv-pack`, and Dynamic Workload Scheduler [DWS] Flex Start)
> **Lakehouse & Infrastructure Assets:** `` `project_lakehouse`.gold.customer_order_features ``, `gs://my-project-id-spark-staging/envs/spark_ml_venv.tar.gz#environment`, and `infra/build_venv_archive.py`

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Configure Managed Service for Apache Spark Serverless batches and Dataproc clusters on **Google Axion ARM64 (`c4a-standard-4`, `c4a-standard-8`, `c4a-highmem-8`)** processors to improve price-performance for CPU-bound feature engineering and columnar preprocessing.
2. Enable **Serverless Spark Autotuning** (`AutotuningConfig` scenarios: `SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`) so recurring batch pipelines automatically right-size executor memory, shuffle partitions, and broadcast thresholds across runs.
3. Package hermetic Python virtual environments with **`venv-pack`** (`infra/build_venv_archive.py` $\to$ `gs://my-project-id-spark-staging/envs/spark_ml_venv.tar.gz#environment` + `spark.pyspark.python=./environment/bin/python`) while avoiding cross-architecture (`x86_64` vs `aarch64`) native wheel mismatches.
4. Schedule cost-optimized batch and L4 GPU workloads using **Dynamic Workload Scheduler (DWS) Flex Start** (`enable_dws_flex_start=True`, `spark.dataproc.executor.provisioning.mode="queue"`, `spark.dataproc.driver.provisioning.allocationTimeout="1800s"`, `spark.dataproc.executor.provisioning.allocationTimeout="1800s"`) paired with bounded session/batch TTLs (`ttl_seconds=3600`).

## 2. End-to-End Architecture: Four-Pillar Cloud Spark FinOps Engine

The diagram below shows how Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack` hermetic dependency distribution, and DWS Flex Start queue provisioning combine inside `spark_ml_lab.build_serverless_batch_spec(...)`:

```mermaid
flowchart LR
    subgraph Packaging["Pillar 1 — Hermetic Dependency Packaging (venv-pack)"]
        UV["pyproject.toml + uv sync<br/>(Matching CPU ISA: aarch64 or x86_64)"]
        Archive["venv-pack Archive in GCS<br/>gs://my-project-id-spark-staging/envs/spark_ml_venv.tar.gz#environment<br/>spark.pyspark.python=./environment/bin/python"]
        UV --> Archive
    end

    subgraph Compute["Pillar 2 — Google Axion ARM64 Compute (c4a)"]
        Driver["Driver Machine Type<br/>c4a-standard-4 (ARM64 Neoverse V2)"]
        Exec["Executor Machine Type<br/>c4a-standard-8 / c4a-highmem-8"]
        Driver --> Exec
    end

    subgraph Autotune["Pillar 3 — Serverless Autotuning (AutotuningConfig)"]
        Scenarios["autotuning_config.scenarios:<br/>SCALING | BROADCAST_HASH_JOIN | MEMORY"]
    end

    subgraph DWS["Pillar 4 — DWS Flex Start & TTL Governance"]
        Queue["spark.dataproc.executor.provisioning.mode='queue'<br/>allocationTimeout='1800s' (60s..7200s)<br/>+ Bounded Batch/Session TTL (3600s)"]
    end

    Archive --> Driver
    Exec --> Scenarios --> Queue
```

## 🧠 Intuition First

### Startup Amortization (`venv-pack`) & Batch FinOps Sizing
- **What it does:** Separates per-batch cold-start setup (`t_init`) from active partition execution (`t_exec`) so executors spend billed seconds processing data rather than downloading wheels or idling on over-allocated cores.
- **Why you care:** Live PyPI installs burn `120`–`240 s` per batch before a single row is scanned (just like reloading uncached weights without `ModelCache` in batch inference), while unbounded TTLs or oversized x86 executors inflate Serverless DCU bills.
- **Knob to turn:** Pre-pack dependencies with `venv-pack` (`#environment` + `spark.pyspark.python=./environment/bin/python`), select Google Axion ARM (`c4a-standard-8` / `c4a-highmem-8`) for CPU ETL, enable `AutotuningConfig` (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`) across recurring cohorts, queue scarce pools via DWS Flex Start (`provisioning.mode="queue"`, `allocationTimeout="1800s"`), and cap `execution_config.ttl="3600s"`. **Traps to avoid:** `x86_64` C/C++ wheels fail with `ELFCLASS64` on `c4a-*` (`aarch64`) executors, and Serverless Autotuning only adjusts Run `#2+` of a shared cohort.
- **Formula:**
  $$C_{\text{batch}} = (t_{\text{init}} + t_{\text{exec}}) \cdot N_{\text{exec}} \cdot (v \cdot p_{\text{vCPU}} + m \cdot p_{\text{GiB}})$$
- **Python intuition:**
  ```python
  def estimate_batch_cost_usd(t_init_s: float, t_exec_s: float, n_exec: int, hourly_node_usd: float) -> float:
      billed_hours = (t_init_s + t_exec_s) / 3600.0
      return billed_hours * n_exec * hourly_node_usd
  ```
- **Worked example:** Shrinking `t_init_s` from `180 s` (runtime `pip install`) to `12 s` (`venv-pack` unpack) on a `420 s`, `8`-executor batch (`\$0.45`/hr per executor) cuts billed wall time by **`28%`** (`600 s -> 432 s`, or `\$0.60 -> \$0.43` per run) before adding Axion `c4a` `20%`–`35%` price-performance gains and Run `#2+` Autotuning `15%`–`30%` DCU savings.
- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Batching and startup amortization (`17/03`)](../../../../learning/17-inference-optimization-and-serving/03_batching_and_kv_cache_management.ipynb) · [Serving economics simulator (`17/06`)](../../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) · [Folder 00 README](../../../../learning/00-math-for-ai/README.md)

## 3. Pillar 1 — Google Axion ARM64 (`c4a-standard-*`) Compute Architecture

**Google Axion** (`c4a` machine series, built on Arm Neoverse V2 cores) delivers high single-thread IPC and memory bandwidth per vCPU without x86 Simultaneous Multithreading (SMT) contention:

| Machine Shape | Architecture / ISA | vCPUs (Physical Cores) | Memory (GiB) | Primary Spark ML Role |
| :--- | :--- | :---: | :---: | :--- |
| `c4a-standard-4` | ARM64 (`aarch64`) | 4 | 16 GiB | Serverless Batch / Session Driver node (`spark.dataproc.driver.machineType`) |
| `c4a-standard-8` | ARM64 (`aarch64`) | 8 | 32 GiB | Balanced Iceberg / Parquet feature engineering executors (`spark.dataproc.executor.machineType`) |
| `c4a-highmem-8` | ARM64 (`aarch64`) | 8 | 64 GiB | High-cardinality `MinHashLSH`, `PCA`, and wide hash-join executors |

> [!CAUTION]
> **Native Wheel ISA Compatibility (`x86_64` vs. `aarch64`):**
> Pure-Python wheels (`py3-none-any.whl`) run identically on x86 and Axion ARM (`c4a`). However, compiled C/C++/Rust extensions (`numpy`, `pyarrow`, `scikit-learn`, `pyiceberg`, `xgboost`) embed architecture-specific ELF shared objects (`.so`). If you run `venv-pack` on an `x86_64` Cloudtop workstation and ship that archive to `c4a-standard-8` (`aarch64`) executors, Python raises `ImportError: cannot open shared object file: Exec format error (ELFCLASS64 / EM_X86_64 on EM_AARCH64)`. Always build `aarch64` archives on an ARM builder (`c4a` VM or Cloud Build `aarch64` container) when targeting `c4a-*` executors!

## 4. Pillar 2 — Serverless Spark Autotuning (`AutotuningConfig`)

When recurring batch feature pipelines run with a shared cohort or lineage label, **Managed Service for Apache Spark Autotuning** inspects prior execution telemetry (GC pause percentage, shuffle spill bytes, broadcast OOMs, and executor idle time) and automatically tunes the next run across three scenarios:

1. **`SCALING`:** Adjusts initial and maximum executor counts and dynamic allocation ramp rates to minimize DCU-seconds per job.
2. **`BROADCAST_HASH_JOIN`:** Dynamically tunes `spark.sql.autoBroadcastJoinThreshold` based on observed driver/executor memory headroom and post-filter table sizes.
3. **`MEMORY`:** Rebalances `spark.executor.memory`, `spark.executor.memoryOverhead`, and off-heap memory fractions to prevent disk spill and container `OOMKilled` exits.

## 5. Pillar 3 — Hermetic `venv-pack` Archive Distribution (`#environment`)

Installing PyPI packages dynamically at executor startup wastes 2–4 minutes per batch and introduces external network fragility. Using `infra/build_venv_archive.py` (`venv-pack`), we bundle the virtual environment once into Cloud Storage:

- **Archive URI Format:** `gs://my-project-id-spark-staging/envs/spark_ml_venv.tar.gz#environment`
- **Automatic Unpack & Interpreter Binding:** Dataproc Serverless unpacks the archive into `./environment/` in every driver and executor working directory, and `spark_ml_lab.build_serverless_batch_spec` binds `spark.pyspark.python=./environment/bin/python` (`< 15 s` unpack).

## 6. Pillar 4 — Dynamic Workload Scheduler (DWS) Flex Start & TTL Governance

For batch ML training and large feature backfills, **Dynamic Workload Scheduler (DWS) Flex Start** queues the batch request for up to `allocationTimeout` (`60s` to `7200s`, e.g. `"1800s"`) until discounted or pooled capacity (especially scarce NVIDIA L4 GPUs or large core pools) is available as an atomic unit:

| DWS / FinOps Property | Required Value | Validation Contract in `spark_ml_lab.batches` |
| :--- | :--- | :--- |
| `spark.dataproc.executor.provisioning.mode` | `"queue"` | Enabled when `enable_dws_flex_start=True` |
| `spark.dataproc.driver.provisioning.allocationTimeout` | `"1800s"` | Must match `^[0-9]+s$` within `[60s, 7200s]` |
| `spark.dataproc.executor.provisioning.allocationTimeout` | `"1800s"` | Must match `^[0-9]+s$` within `[60s, 7200s]` |
| `execution_config.ttl` | `"3600s"` | Hard upper bound `[60s, 14400s]` preventing zombie jobs |

## 7. Official Documentation References

- [Google Cloud Managed Service for Apache Spark — Autotuning Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/autotuning)
- [Using Custom Python Dependencies with `venv-pack` on Managed Spark](https://docs.cloud.google.com/dataproc-serverless/docs/guides/custom-containers#use_a_python_virtual_environment_archive)
- [Google Axion ARM (`C4A`) Virtual Machines on Compute Engine](https://docs.cloud.google.com/compute/docs/general-purpose-machines#c4a_series)
- [Dynamic Workload Scheduler (DWS) Flex Start Provisioning](https://docs.cloud.google.com/dataproc-serverless/docs/guides/properties)

## 8. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`03.3_axion_arm_autotuning_and_spark_finops.ipynb`](03.3_axion_arm_autotuning_and_spark_finops.ipynb) | 5-badge, 8-stage interactive cloud notebook with Stage 5 DWS `allocationTimeout` / `venv-pack` Break-It and sanitized outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script (`c4a-standard-8`, `autotuning_scenarios`, `venv-pack`, `allocationTimeout="1800s"`) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.3_axion_arm_autotuning_and_spark_finops/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for Axion ARM (`c4a`), Autotuning, `venv-pack`, and DWS `allocationTimeout` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.3_axion_arm_autotuning_and_spark_finops/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.3_axion_arm_autotuning_and_spark_finops/solution.py --dry-run` |

## 9. FinOps Lever Comparison & Workload Applicability Matrix

Combining Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack`, and Dynamic Workload Scheduler (DWS) Flex Start targets four distinct cost and reliability bottlenecks:

| FinOps Pillar | Primary Cost / Latency Bottleneck Addressed | Typical Savings / Impact | Incompatible Workloads / Constraints |
| :--- | :--- | :--- | :--- |
| **Google Axion ARM (`c4a-standard-*` / `c4a-highmem-*`)** | Per-vCPU compute cost and energy consumption on CPU-bound ETL, Parquet/Iceberg scans, and tree/linear ML | 20%–35% lower compute cost per batch vs. comparable x86 shapes | Workloads requiring NVIDIA L4 GPUs (`g2-standard-*`, which are x86_64) or x86-only closed-source native `.so` binaries |
| **Serverless Autotuning (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`)** | Over-allocated `initialExecutors`, suboptimal `autoBroadcastJoinThreshold`, and executor OOM / disk spill on recurring pipelines | 15%–30% DCU reduction on Run #2+ of a recurring batch cohort | One-off ad-hoc queries with no prior execution history in the cohort |
| **Hermetic `venv-pack` Archive (`#environment`)** | Cold-start PyPI download time (2–4 min/batch) and transient PyPI network failures | Eliminates runtime `pip install`; $< 15\text{ s}$ archive unpack across executors | Archives compiled on macOS or x86_64 cannot be mounted onto `c4a` ARM64 (`aarch64`) executors if they include C/C++ wheels |
| **DWS Flex Start (`provisioning.mode="queue"`, `allocationTimeout="1800s"`)** | Immediate `RESOURCE_EXHAUSTED` failures during regional GPU or large-pool spikes | Queues atomic capacity allocation up to `allocationTimeout` (`60s`–`7200s`) | Interactive notebooks requiring sub-minute latency (use on-demand interactive sessions instead) |

## 10. Stage 5 Break-It Playbook & ARM64 `venv-pack` Packaging Checklist

### 10.1 Stage 5 Break-It: Fail-Fast DWS & `venv-pack` Contract Enforcement
In `spark_ml_lab.batches.build_serverless_batch_spec`, two common configuration errors are intercepted before any Cloud Dataproc API call is made:

1. **Invalid DWS `allocationTimeout` Format or Range:**
   - **Rule:** `dws_allocation_timeout` must be a protobuf duration string ending in `'s'` (for example `"1800s"`) whose integer value lies within `[60, 7200]`.
   - **Break-It Trigger:** Passing `dws_allocation_timeout="1800"` (missing `'s'`) or `"10s"` (below the 60-second minimum) raises `ValueError` immediately.
2. **Invalid `venv_archive_gcs_uri` Extension:**
   - **Rule:** `venv_archive_gcs_uri` must point to a `.tar.gz` or `.tgz` archive generated via `venv-pack` or `conda-pack` (with optional `#environment` fragment).
   - **Break-It Trigger:** Passing a raw `.whl` or `.py` URI raises `ValueError: venv_archive_gcs_uri must point to a .tar.gz or .tgz archive created with venv-pack or conda-pack`.

### 10.2 Cross-Architecture `venv-pack` Build Rules (`aarch64` vs `x86_64`)
When building `spark_ml_venv.tar.gz` via `infra/build_venv_archive.py`:
1. **Match the Target Executor ISA:** Python packages with native compiled extensions (`pyarrow`, `numpy`, `scipy`, `xgboost`, `torch`) embed CPU-architecture-specific shared objects (`manylinux_2_28_aarch64` vs `manylinux_2_28_x86_64`).
2. **Separate GCS Prefixes by Architecture:** When running both Google Axion ARM (`c4a-standard-8`) CPU batches and NVIDIA L4 (`g2-standard-8`) GPU batches in the same project, publish two distinct archives:
   - `gs://my-project-id-spark-staging/envs/spark_ml_venv_aarch64.tar.gz#environment` for `c4a-*` batches.
   - `gs://my-project-id-spark-staging/envs/spark_ml_venv_x86_64.tar.gz#environment` for `n2-*` / `g2-*` batches.
3. **Always Include `#environment`:** Appending `#environment` to the GCS URI tells Managed Service for Apache Spark to symlink the unpacked root directory as `./environment`, matching `spark.pyspark.python=./environment/bin/python`.

### 10.3 Serverless Autotuning Cohort Lifecycle (`cohort` Identification)
How does Managed Service for Apache Spark link recurring runs of the same pipeline so Autotuning can apply learned recommendations?
1. **Explicit Cohort Tagging:** Set `spark.dataproc.autotuning.cohort` (or use a consistent Cloud Composer / Vertex AI Pipelines task identifier) so successive daily or hourly batch submissions join the same historical cohort.
2. **Inspecting Applied Recommendations:** After a batch finishes, inspect the `RuntimeInfo.approximateUsage` and autotuning diagnostics in the Dataproc Batches API response to compare baseline DCU-seconds against autotuned DCU-seconds.

### 10.4 Google Axion ARM (`c4a`) Machine Shape Selection Matrix
Select the appropriate `c4a` machine family tier based on shuffle-to-compute intensity and feature dimensionality:

| Google Axion ARM Shape | vCPUs | Memory (GiB) | Memory-to-vCPU Ratio | Target Spark ML / Lakehouse Workload |
| :--- | :---: | :---: | :---: | :--- |
| `c4a-standard-4` | $4$ | $16\text{ GiB}$ | $4\text{ GiB / vCPU}$ | Serverless batch driver node (`spark.dataproc.driver.machineType`) |
| `c4a-standard-8` | $8$ | $32\text{ GiB}$ | $4\text{ GiB / vCPU}$ | Standard BigLake Iceberg ETL, feature hashing, and SQL transformations |
| `c4a-standard-16` | $16$ | $64\text{ GiB}$ | $4\text{ GiB / vCPU}$ | High-parallelism Parquet/Iceberg scans and distributed `CrossValidator` grid search |
| `c4a-highmem-8` | $8$ | $64\text{ GiB}$ | $8\text{ GiB / vCPU}$ | Wide `BroadcastHashJoin` pipelines, `PCA` Gramian covariance, and LSH deduplication |
| `c4a-highmem-16` | $16$ | $128\text{ GiB}$ | $8\text{ GiB / vCPU}$ | High-depth `GBTClassifier` / `RandomForestClassifier` training with large `maxBins` |

### 10.5 Sizing `dws_allocation_timeout` & Batch `ttl_seconds`
1. **`dws_allocation_timeout` (`60s`–`7200s`):** Controls how long DWS Flex Start waits in the provisioning queue before failing if capacity is unavailable. For hourly/daily SLA feature backfills, `"1800s"` (30 minutes) balances high allocation success against prompt alerting.
2. **`execution_config.ttl` (`ttl_seconds`, `60s`–`14400s`):** Caps the total wall-clock lifetime of the batch (`"3600s"` default in `spark_ml_lab.batches`) so runaway shuffles or hung UDFs never accrue unbounded compute charges.

## 11. Pre-Submission Self-Check for Lesson `03.3`
- [ ] `spark.dataproc.driver.machineType` and `spark.dataproc.executor.machineType` specify Google Axion ARM (`c4a-standard-4`, `c4a-standard-8`, or `c4a-highmem-*`).
- [ ] `autotuning_config.scenarios` includes `["SCALING", "BROADCAST_HASH_JOIN", "MEMORY"]`.
- [ ] `venv-pack` archive URI ends with `.tar.gz#environment` and binds `spark.pyspark.python=./environment/bin/python`.
- [ ] DWS Flex Start sets `spark.dataproc.executor.provisioning.mode="queue"` and `spark.dataproc.executor.provisioning.allocationTimeout="1800s"`.
- [ ] Stage 5 Break-It catches unitless DWS `allocationTimeout="1800"` and raw `.whl` `venv_archive_gcs_uri` inputs fail-fast with `ValueError`.
- [ ] `execution_config.ttl` is bounded (`"3600s"`) to prevent runaway Serverless batch charges.
- [ ] Cross-architecture `venv-pack` builds (`aarch64` for `c4a-*` vs `x86_64` for `n2-*`/`g2-*`) are isolated in dedicated Cloud Storage prefixes.
- [ ] Committed notebook outputs contain zero real project IDs (`my-project-id` only).
- [ ] All remote sessions are cleaned up via `teardown_owner("03_3_axion_autotuning_finops")`.


