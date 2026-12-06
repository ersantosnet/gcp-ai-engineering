# Lesson 10.1 — Lakehouse MLOps: Iceberg Snapshot Reproducibility, `GCS FUSE` + `HNS` + `Rapid Cache`, `FeatureOnlineStore` & `ModelMonitoringService`

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 10 — Lakehouse MLOps, AgentOps, AIOps & Capstone](../README.md)
**Companions:** [Lecture 10](../../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) · [ADR 10](../../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Suppose your retail demand-forecasting model suddenly under-predicts Monday peak volume by `18%`. An auditor asks you to rebuild the exact model trained three weeks ago—yet the nightly ETL job overwrote the Parquet training directory twenty-one times since then, your GPU workers burned half their runtime listing flat GCS prefixes across epochs, and nobody noticed that incoming basket size shifted two standard deviations before checkout inventory ran dry.

A production **Lakehouse MLOps** stack prevents all three failures without duplicating terabytes of training data into fragile CSV dumps:

1. **Immutable Training Splits:** Pin every training run to an Apache Iceberg **`snapshot_id`** (and BigQuery `FOR SYSTEM_TIME AS OF` timestamp) protected by a named Iceberg **Tag**, turning any Gold Data Product (or reference schema modeled on `ml_datasets`) into a bit-reproducible feature source.
2. **High-Throughput POSIX Training Reads:** Pair **Cloud Storage FUSE (`GCS FUSE`)** with **Hierarchical Namespace (`HNS`)** buckets and zonal **Rapid Cache** so PyTorch, JAX, and XGBoost workers stream multi-epoch Parquet shards at SSD speed with atomic directory checkpoint renames.
3. **Zero-Skew Feature Serving & Drift Alerting:** Sync the exact same Gold BigQuery/Iceberg feature table via a **`FeatureView`** into a Vertex AI **`FeatureOnlineStore`** for sub-10 ms inference lookups, and evaluate live `VertexEndpointLogs` against the pinned training baseline inside **`ModelMonitoringService`** (`ModelMonitoringBigQuerySource`) using Population Stability Index (`PSI`) and training-serving skew thresholds.

> **Math Intuition & Go Deeper:** Connect `PSI`, symmetric KL divergence, quantile binning, and evaluation statistics to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Probability & Information](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb), [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), and [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb). For deeper distributed training and KFP v2 labs, explore sibling workshops [Agent Platform MLOps](../../../agent-platform-mlops/README.md) and [Apache Spark ML](../../../apache-spark-ml/README.md).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Construct an immutable **Iceberg snapshot-pinned training manifest** (`snapshot_id`, `FOR SYSTEM_TIME AS OF`, Iceberg release tag, and retention safeguard against the `5`-day Lakehouse auto-GC default).
2. Configure **Cloud Storage FUSE (`GCS FUSE`)** over an **`HNS`** bucket paired with zonal **Rapid Cache** for multi-epoch training throughput and atomic checkpoint commits.
3. Publish a certified Gold Lakehouse Data Product as a Vertex AI **`FeatureView`** inside a **`FeatureOnlineStore`** (comparing Bigtable-backed vs. Optimized serving, `FeatureViewDirectWrite`, and `SearchNearestEntities`).
4. Author a **`ModelMonitoringService`** (`ModelMonitor` + `ModelMonitoringJob`) configuration using `ModelMonitoringBigQuerySource` and compute deterministic **`PSI`** drift and training-serving skew alerts in SQL and Python.
5. Connect structured order history with customer-feedback signals following the official [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial).

## End-to-End Lakehouse MLOps Architecture

```mermaid
flowchart LR
    subgraph Lakehouse["Lakehouse Storage (us-central1)"]
        ICE["Iceberg Gold Table (P.C.N.T)<br/>snapshot_id + Release Tag"]
        GCS["GCS HNS Bucket<br/>+ Zonal Rapid Cache (SSD)"]
        PUB["US Public Reference Concept<br/>(gs://lakehouse-public-data / ml_datasets)"]
    end

    subgraph Train["Reproducible Training"]
        FUSE["GCS FUSE POSIX Mount<br/>(parallel-downloads + file-cache)"]
        KFP["KFP v2 Training Pipeline<br/>(Pinned Snapshot Manifest)"]
        REG["Model Registry<br/>(Versioned Artifact, $0 Storage)"]
    end

    subgraph Serve["Online Serving & Monitoring"]
        FV["BigQuery Gold FeatureView<br/>(Point-in-Time Features)"]
        FOS["Vertex AI FeatureOnlineStore<br/>(FetchFeatureValues / Vector ANN)"]
        LOG["VertexEndpointLogs<br/>(BigQuery us-central1)"]
        MON["ModelMonitoringService<br/>(ModelMonitoringBigQuerySource + PSI)"]
    end

    ICE --> GCS --> FUSE --> KFP --> REG
    PUB -. "Schema Inspiration (Separate US Job)" .-> KFP
    ICE --> FV --> FOS
    REG --> FOS
    FOS --> LOG --> MON
    ICE --> MON
```

## Deep-Dive Technical Mechanics

### 1. Apache Iceberg Snapshot-Pinned Training & the Auto-GC Tag Rule

Every commit on an Apache Iceberg table appends a new metadata file (`vN.metadata.json`) referencing an immutable `snapshot_id`. Recording that `snapshot_id` alongside the BigQuery `FOR SYSTEM_TIME AS OF` timestamp inside Model Registry metadata guarantees exact lineage between model weights and training rows.

- **Critical Auto-GC Safeguard:** When Lakehouse automated table management is enabled (`gcp.biglake.table-management.enabled = true`, Lesson `01.4`), unreferenced snapshots expire after `5` days (`history.expire.max-snapshot-age-ms = 432000000`) by default. Always pin a named **Iceberg Tag** (for example, `tag_demand_v2026_11`) on every production training snapshot; auto-GC skips files reachable from active tags or branches until you explicitly drop the tag after model retirement.
- **Dual-Location Boundary for `ml_datasets`:** The read-only Borderless Lakehouse public warehouse `gs://lakehouse-public-data` (location `US`) contains reference namespaces including `ml_datasets`. Run exploratory reads against `US` public datasets in a separate `US`-scoped job (`x-goog-user-project` billing the caller) and execute all writable Gold feature engineering, `FeatureView` syncs, and endpoint logging co-located in **`us-central1`**.

### 2. `GCS FUSE` + `HNS` + `Rapid Cache` Mount Configuration

| Setting / Capability | Recommended Value | Why It Matters for ML Training |
| :--- | :--- | :--- |
| **Bucket Namespace** | `hierarchical_namespace.enabled = true` (`HNS`) | True directory nodes provide atomic checkpoint folder renames and up to `8x` higher initial bucket QPS than flat object buckets. |
| **Zonal Read Cache** | **Rapid Cache** *(formerly Anywhere Cache)* in worker zone (`us-central1-a`) | Serves repeated multi-epoch Parquet/TFRecord/WebDataset reads from zonal SSDs at single-digit-millisecond latency without re-fetching cold storage. |
| **`file-cache.enable-parallel-downloads`** | `true` (paired with local NVMe `cache-dir`) | Splits large `256 MB` compacted Iceberg Parquet files across concurrent HTTP streams to saturate NIC bandwidth. |
| **`metadata-cache.ttl-secs`** | `-1` (read-only pinned snapshot mount) | Eliminates repeated `stat()` / `list()` RPCs because pinned Iceberg snapshot files are immutable. |
| **`implicit-dirs`** | `true` (safe fallback for mixed prefixes) | Exposes directory structures cleanly inside POSIX data loaders. |

### 3. Gold Data Product -> Vertex AI `FeatureOnlineStore`

BigQuery serves as the offline feature store behind Gemini Enterprise Agent Platform (formerly Vertex AI). A **`FeatureView`** materializes columns from a Gold BigQuery table or view (including views over Iceberg `P.C.N.T` tables) into a **`FeatureOnlineStore`**:

| Serving Mode | Supported RPCs & Operations | Best Workload Fit |
| :--- | :--- | :--- |
| **Bigtable Online Serving** | `FetchFeatureValues`, `StreamingFetchFeatureValues`, `FeatureViewDirectWrite` | Predictable high-QPS key-value tabular feature lookups with autoscaling node pools. |
| **Optimized Online Serving** | `FetchFeatureValues`, `StreamingFetchFeatureValues`, `SearchNearestEntities` | Sub-10 ms feature retrieval combined with approximate nearest-neighbor (`ANN`) vector search over `gemini-embedding-2` customer or product embeddings. |

Use a `cron` sync schedule for batch Gold features (daily/hourly customer LTV and 30-day rolling order totals) and `FeatureViewDirectWrite` for sub-second streaming counters arriving from Pub/Sub or Continuous Queries (Module `05`).

### 4. `ModelMonitoringService` & Operational Drift Math (`PSI`)

`ModelMonitoringService` runs `ModelMonitor` and `ModelMonitoringJob` workloads over `ModelMonitoringBigQuerySource` (comparing the snapshot-pinned training table against live `VertexEndpointLogs` written in `us-central1`) or `ModelMonitoringGcsSource`.

Track numeric distribution drift across $K$ training-defined quantile bins with the **Population Stability Index (`PSI`)** (clamping empty bins at $\epsilon = 10^{-6}$):

$$\text{PSI}(p, q) = \sum_{k=1}^{K} (p_k - q_k) \ln\left(\frac{p_k}{q_k}\right)$$

And measure **effective training-read cache speedup** when a fraction $h \in [0, 1]$ of multi-epoch reads hit zonal Rapid Cache at latency $t_{\text{cache}}$ instead of standard GCS latency $t_{\text{gcs}}$:

$$t_{\text{eff}} = h \cdot t_{\text{cache}} + (1 - h) \cdot t_{\text{gcs}}$$

```python
import numpy as np

# 1. PSI drift check: < 0.10 OK, 0.10..0.25 WARN, >= 0.25 CRITICAL
p = np.array([0.25, 0.25, 0.25, 0.25])
q = np.array([0.10, 0.20, 0.30, 0.40])
psi = float(np.sum((p - q) * np.log(np.clip(p, 1e-6, 1.0) / np.clip(q, 1e-6, 1.0))))
assert psi > 0.25  # CRITICAL -> trigger retrain or Auto-DQ check

# 2. Rapid Cache effective read latency (ms): h=0.92, t_cache=2.0 ms, t_gcs=28.0 ms
t_eff_ms = 0.92 * 2.0 + 0.08 * 28.0  # 4.08 ms (6.86x faster than cold GCS)
```

### 5. Demand Forecasting + Customer Feedback Workflow

In the [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial), teams unite structured retail demand history in Lakehouse Apache Iceberg tables with unstructured customer feedback (classified or embedded with `gemini-3.8-flash` / `gemini-embedding-2` on `global`) so forecasting models incorporate sudden sentiment drops (for example, packaging defects or regional shipping delays) alongside price and seasonality covariates.

## Hands-On Execution Guide

```bash
# 1. Render offline MLOps specs (snapshot manifest, GCS FUSE YAML, FeatureView, PSI check) ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/demo.py --print-plan

# 2. Free live BigQuery dry-run estimate in us-central1 ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/demo.py --sql-dry-run

# 3. Guarded LIVE-CORE execution (requires active ADC + us-central1 seeded tables)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/demo.py

# 4. Inspect exercise stub & verify solution.py offline
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/exercise.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook executing Iceberg snapshot manifests, `GCS FUSE` + `HNS` + `Rapid Cache` latency calculations, `FeatureOnlineStore` / `ModelMonitoringService` payloads, and `PSI` drift classification. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI generating validated training manifests, GCS FUSE mount configs, Feature Store & Model Monitoring specs, and running guarded Gold feature SQL. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` exits `0`; default raises `NotImplementedError`) to implement `compute_psi_drift()` and `build_feature_monitoring_bundle()`. |
| [`solution.py`](./solution.py) | Reference implementation computing smoothed `PSI` with `OK`/`WARN`/`CRITICAL` actions and building snapshot-tagged FeatureView + ModelMonitor payloads. |
| [`demo.sql`](./demo.sql) | `us-central1` GoogleSQL creating a point-in-time Gold ML feature view, demonstrating `FOR SYSTEM_TIME AS OF` snapshot reproducibility, and scoring quantile `PSI` drift. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` directives for region-level feature skew aggregation. |
| [`solution.sql`](./solution.sql) | Complete reference SQL comparing baseline training feature quantiles against live serving windows to flag `WARN`/`CRITICAL` drift. |

## Production Verification Checklist

- [ ] Every Model Registry version records its exact Iceberg `snapshot_id`, `FOR SYSTEM_TIME AS OF` timestamp, and pinned release tag.
- [ ] Training GCS buckets in `us-central1` enable `HNS`, UBLA, enforced PAP, and zonal **Rapid Cache** before mounting `GCS FUSE`.
- [ ] `FeatureView` offline source points to a certified Gold Data Product in `us-central1` (never crossing directly into `US` public datasets inside a single join).
- [ ] `ModelMonitoringJob` compares `ModelMonitoringBigQuerySource` baseline vs. `VertexEndpointLogs` with automated alerts at `PSI >= 0.10` (warn) and `PSI >= 0.25` (critical).
- [ ] All BigQuery queries enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor).

## Official Documentation Links

- [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial)
- [Lakehouse Public Datasets Reference (`ml_datasets` in `US`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Lakehouse Iceberg Table Options (Snapshot Expiry & Auto-GC)](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [BigQuery Table Snapshots & Reproducibility](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
