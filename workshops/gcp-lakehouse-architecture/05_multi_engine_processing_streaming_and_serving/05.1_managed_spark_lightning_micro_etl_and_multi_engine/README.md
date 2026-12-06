# Lesson 05.1 — Managed Service for Apache Spark, Lightning Engine, Micro-ETL & Multi-Engine Concurrency

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-OPT-IN` · **Writable Region:** `us-central1` · **Read-Only Public Benchmarks:** `US`
**Navigation:** [Module 05 Index](../README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Lecture 05](../../lectures/05_multi_engine_processing_streaming_and_serving.md) · [ADR 05](../../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md) · [Next: Lesson 05.2](../05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/README.md)

## Overview & Learning Objectives

Running every data job on a single oversized distributed engine wastes startup latency and idle compute, while isolating teams on incompatible storage formats multiplies ETL copies. In this lesson you engineer a **multi-engine compute fabric** over the regional `us-central1` **Lakehouse runtime catalog** (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`)—combining **Managed Service for Apache Spark** (with **Lightning Engine**), **Spark Stored Procedures**, JVM-free **Cloud Run Jobs** micro-ETL (`PyIceberg`, `deltalake`, `DuckDB`), **Apache Flink**, **Trino**, and a logical **Property Graph over Iceberg** bridge.

After completing this lesson, you will be able to:

1. Select between BigQuery SQL, **Managed Service for Apache Spark** (serverless + optional thin `[spark-connect]`), **Legacy GCE Dataproc (YARN)**, **Spark Stored Procedures**, and **Cloud Run Jobs** micro-ETL (`PyIceberg` / `deltalake` / `DuckDB`).
2. Qualify Spark workloads for **Lightning Engine** (Apache Gluten + Meta Velox) via **`run-nqe-tool`**, right-size on **C4A Axion** (Arm64), and schedule elastic batches with **Dynamic Workload Scheduler (`DWS`)**.
3. Configure multi-engine Iceberg REST catalog access with caller billing (`x-goog-user-project`), **credential vending**, and the exact **`rest.auth.type` split** (`"google"` vs. `"org.apache.iceberg.gcp.auth.GoogleAuthManager"`).
4. Coordinate concurrent open engines—including **BigQuery Storage API** compute delegation, **Apache Flink** plus **BigQuery Engine for Apache Flink** (`managedflink`, `roles/managedflink.developer`, Beta), **Trino `481+`** (credential vending) and **`482+`** (Iceberg Views), and **Delta Lake** tables managed by Spark.
5. Benchmark read-only **`US` Borderless Lakehouse Public Datasets** (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) cleanly without violating dual-location isolation, and expose Iceberg entities through a zero-copy `graph-iceberg` property graph.

## 🧠 Intuition First: Why Right-Sizing Beats "Spark Everything"

Imagine shipping parcels across a city. A 18-wheeler freight truck achieves unbeatable cost-per-kilogram on a `20-ton` warehouse transfer, yet using it to deliver a single `2 kg` envelope spends 95% of its time idling in loading docks. Distributed compute engines obey the exact same fixed-cost physics.

A serverless **Managed Service for Apache Spark** batch carries a fixed provisioning and planning startup cost $T_{\text{init}}$ (typically tens of seconds), then tears through terabytes at massive aggregate cluster bandwidth. A single-node **Cloud Run Job** running **DuckDB**, **PyIceberg**, or **`deltalake`** starts in roughly a second with zero JVM heap overhead and processes `100 MB`–`20 GB` in memory over vectorized C++/Rust kernels.

Similarly, inside Spark itself, replacing row-by-row JVM bytecode operators with **Lightning Engine** (Apache Gluten + Meta Velox C++ SIMD execution) speeds up contiguous columnar scans and hash joins—just like switching from hand-counting coins to a high-speed sorter. However, any unsupported Python row UDF forces a round-trip conversion back to JVM rows, which is why **Amdahl's Law** makes `run-nqe-tool` qualification mandatory before flipping production flags.

> **Math Intuition & Go Deeper:** Connect vectorized SIMD kernels, startup amortization, and Amdahl's speedup directly to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Native Execution Speedup (Amdahl)

If `run-nqe-tool` reports that fraction $f \in [0, 1]$ of a Spark stage's CPU time offloads cleanly to Velox native C++ operators at speedup factor $k > 1$, the maximum end-to-end speedup is:

$$S_{\text{nqe}} = \frac{1}{(1 - f) + f / k}$$

```python
# Compare Lightning Engine speedup when native coverage is 35% vs 85% (k = 4.0x)
for coverage in (0.35, 0.85):
    speedup = 1.0 / ((1.0 - coverage) + coverage / 4.0)
    print(f"coverage={coverage:.0%} -> max_speedup={speedup:.2f}x")
```

When only `35%` of CPU time qualifies (for example, due to row-wise Python UDFs), even a `4x` native kernel yields `1.36x` overall; raising coverage to `85%` lifts speedup to `2.76x`—turning qualification into an immediate FinOps gate.

## Multi-Engine Architecture & Decision Matrix

All engines share one governed storage layer in **`us-central1`** via either the regional **Apache Iceberg REST catalog** (credential vending) or the **BigQuery Storage API** (compute delegation preserving column masking and row-level security).

```mermaid
flowchart TB
    subgraph Clients["Right-Sized Compute Stations"]
        BQ["BigQuery SQL &<br/>Property Graph (ISO GQL)"]
        SP["Managed Service for Apache Spark<br/>(Lightning: Gluten+Velox, Axion, DWS)"]
        SPROC["Spark Stored Procedures<br/>(CALL inside BigQuery)"]
        CR["Cloud Run Jobs Micro-ETL<br/>(PyIceberg / deltalake / DuckDB)"]
        FL["Apache Flink &<br/>managedflink (Beta)"]
        TR["Trino 481+ (Cred Vending)<br/>& 482+ (Iceberg Views)"]
    end

    subgraph Control["Governance & Catalog Plane (us-central1)"]
        IRC["Regional Iceberg REST Catalog<br/>biglake.us-central1.rep.googleapis.com"]
        BQAPI["BigQuery Storage API<br/>(Arrow gRPC Compute Delegation)"]
        HIVE["Lakehouse Hive Catalog Endpoint<br/>(Spark Delta _delta_log/)"]
    end

    subgraph Data["Single-Copy Storage (us-central1)"]
        GCS["Cloud Storage HNS (gs://)<br/>Parquet · Iceberg v2/v3 · Delta"]
        CAP["BigQuery Capacitor Storage"]
    end

    BQ --> CAP
    BQ --> IRC
    SP --> IRC
    SP --> BQAPI
    SP --> HIVE
    SPROC --> IRC
    CR --> IRC
    FL --> IRC
    TR --> IRC
    IRC --> GCS
    HIVE --> GCS
    BQAPI --> CAP
    BQAPI --> GCS
```

### Compute Engine Comparison (Including Legacy Dataproc Boundary)

| Engine | Typical Input Scale | Startup & Idle Cost | Auth & Catalog Mechanism | Primary Sweet Spot |
| :--- | :--- | :--- | :--- | :--- |
| **BigQuery SQL** | MB to PB | Instant; serverless slots or on-demand | Native IAM, CLS/DLP masking, RLS, 4-part `P.C.N.T` | Enterprise analytics, BI serving, SQL transformations, ISO GQL graphs |
| **Managed Service for Apache Spark** | `50 GB` to multi-TB | Serverless batches/sessions; scales to zero (DCU billing) | Regional Iceberg REST (`GoogleAuthManager`) + credential vending; thin optional `[spark-connect]` client | Distributed PySpark/Scala ETL, ML feature engineering, Lightning Engine + Axion + `DWS` |
| **Legacy GCE Dataproc (YARN)** *(comparison row)* | Multi-TB legacy fleets | Managed VMs; master nodes bill while idle; OS/YARN patching | Iceberg REST supported on `2.2.60+` / `2.3.10+` images | Only transitional YARN/HDFS workloads requiring custom VM daemons or kernel packages |
| **Spark Stored Procedures** | `10 GB` to TB | Serverless Spark launched via SQL `CALL` | Cloud resource connection (`BigQueryMetastoreCatalog`); SA needs `roles/bigquery.dataEditor` & `roles/storage.objectUser` | Embedding PySpark transforms directly inside governed BigQuery SQL pipelines |
| **Cloud Run Jobs Micro-ETL** | `< 50 GB` (single-node) | `~1–3 s` cold start; `\$0` idle cost; zero JVM | ADC + `x-goog-user-project` + Iceberg REST credential vending | Partner file drops, API ingestion, `PyIceberg` / `deltalake` / `DuckDB` micro-transforms |
| **Apache Flink & `managedflink` (Beta)** | Continuous low-latency streams | Always-on stateful task managers | Iceberg REST catalog (`roles/managedflink.developer` for BigQuery Engine for Apache Flink Beta) | Sub-second stateful event-time CEP, stream joins, Iceberg streaming sinks |
| **Trino (`481+` / `482+`)** | GB to multi-TB interactive SQL | Managed or GKE/GCE coordinator + workers | Iceberg REST (`481+` credential vending; `482+` Iceberg Views; GCE auth `2.2.65+` / `2.3.11+`, not `3.0`) | Cross-engine interactive SQL teams standardizing on open Trino |

> [!TIP]
> Need hands-on Spark 4.x Connect, deep Gluten/Velox plan analysis, or distributed GPU ML? Explore the sibling [Apache Spark ML Workshop](../../../apache-spark-ml/README.md). To build multi-hop fraud or supply-chain traversals in ISO GQL over your Iceberg tables, continue in the sibling [BigQuery Graph Workshop](../../../bigquery-graph/README.md).

## Key Engineering Details

### 1. Optional Thin `[spark-connect]` Extra & Zero Local JVM

This workshop's core `pyproject.toml` stays 100% JVM-free (zero `pyspark`, zero `py4j`, zero JDK). When connecting interactively from Python to a remote Managed Service for Apache Spark session, opt into the thin client extra:

```bash
uv sync --extra spark-connect --directory workshops/gcp-lakehouse-architecture
```

Never configure non-cloud local Spark masters or loopback Spark Connect hosts in production code; every Spark job submits to remote serverless infrastructure in `us-central1` (requiring the opt-in `enable_spark_network = true` VPC/PGA/Cloud NAT module in `infra/`).

### 2. Lightning Engine, `run-nqe-tool`, C4A Axion & `DWS`

1. **Qualify First (`run-nqe-tool`):** Run the Native Query Execution qualification tool against representative Spark event logs in GCS to quantify offloaded CPU fraction, identify fallback operators, and verify zero accuracy drift.
2. **Enable Serverless Lightning Engine:** Select the Lightning Engine runtime tier (`spark.dataproc.engine=lightningEngine` / serverless tier configuration) to accelerate Parquet/Iceberg scans, joins, and aggregations over Velox C++ vectors.
3. **Evaluate C4A Axion (Arm64) & `DWS`:** Benchmark Arm64 container images on C4A Axion instances for compute efficiency, and apply **Dynamic Workload Scheduler (`DWS`)** flex-start queuing to non-urgent nightly compaction or backfills.

### 3. Spark Stored Procedures & Delta Lake Interoperability

BigQuery executes Spark SQL and PySpark stored procedures directly against the Lakehouse runtime catalog via a Spark Cloud resource connection (`CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS (engine='SPARK', ...)`). Creating tables requires `roles/bigquery.dataEditor` and `roles/storage.objectUser` on the connection's service account; downstream BigQuery readers require `roles/bigquery.dataViewer`, `roles/bigquery.user`, and `roles/storage.objectViewer`.

For existing **Delta Lake** tables (`_delta_log/`), Apache Spark manages read/write access through the Lakehouse Hive catalog endpoint ([Use Delta Lake tables with Spark](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)), while BigQuery reads them as read-only external tables (without BigQuery CDC or Storage Read API). When unified read access is needed across Iceberg engines without copying Parquet data, enable Delta UniForm.

### 4. Exact `rest.auth.type` Split & Read-Only `US` Public Iceberg Benchmarks

Two authentication property values appear across Google Cloud Lakehouse clients—using the wrong one fails catalog initialization:

- **`spark_sql` / Iceberg `1.10+` CLI mode:** `rest.auth.type = "google"`
- **`dataproc_session` (Managed Service for Apache Spark):** `rest.auth.type = "org.apache.iceberg.gcp.auth.GoogleAuthManager"`

Both modes require `header.x-goog-user-project = <PROJECT_ID>` (caller billing) and `header.X-Iceberg-Access-Delegation = "vended-credentials"` (short-lived storage tokens). You can probe both read-only **`US`** Borderless Lakehouse Public Datasets zero-setup through `https://biglake.googleapis.com/iceberg/v1/restcatalog`:

- **`gs://lakehouse-public-data`** — multi-domain benchmark catalog including `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, and `geo_us_boundaries`.
- **`gs://biglake-public-nyc-taxi-iceberg`** — taxi trip benchmarks (`public_data.nyc_taxicab` and `public_data.nyc_taxicab_2021`).

> [!WARNING]
> **Dual-Location Guard:** Both public Iceberg warehouses reside in multi-region **`US`**. Never join them directly with writable **`us-central1`** workshop tables in the same SQL statement; keep public benchmark reads strictly scoped to `location="US"`.

### 5. Cloud Run Jobs Micro-ETL (`PyIceberg`, `deltalake`, `DuckDB`)

For `< 50 GB` ingestion and cleanup jobs, containerize a Python `3.12` script on **Cloud Run Jobs** using `DuckDB` for vectorized SQL transforms, `PyIceberg` for atomic Iceberg REST commits, or `deltalake` (`delta-rs`) for Delta writes—zero JVM startup cost and lazy module loading so CLI dry-run checks remain fast.

### 6. Graph-over-Iceberg Bridge (`graph-iceberg`)

BigQuery `CREATE OR REPLACE PROPERTY GRAPH` projects node tables (such as `customers` and `orders`) and edge tables directly over BigQuery Native and Iceberg tables without copying data into a separate graph engine. Run `demo.sql` to inspect the property graph DDL and `MATCH` traversal preview.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook covering engine selection, `rest.auth.type` split, Lightning Engine Amdahl sizing, local `DuckDB`/`deltalake`/`PyIceberg` micro-ETL contract, Trino/Flink matrix, and optional read-only `US` public dataset probe |
| [`demo.py`](./demo.py) | `LIVE-OPT-IN` runnable CLI (`--print-plan`, `--sql-dry-run`, and local micro-ETL + multi-engine contract check) |
| [`exercise.py`](./exercise.py) | Hands-on TODO exercise: implement `select_compute_engine()` and `validate_trino_capabilities()` |
| [`solution.py`](./solution.py) | Complete reference solution with deterministic verification checks |
| [`demo.sql`](./demo.sql) | Spark Stored Procedure over Lakehouse catalog, 4-part `P.C.N.T` query, and `graph-iceberg` property graph bridge |
| [`exercise.sql`](./exercise.sql) | Starter SQL exercise adding a regional multi-engine aggregation and Spark procedure call |
| [`solution.sql`](./solution.sql) | Complete worked SQL reference |

```bash
# 1. Offline plan & static SQL guardrail verification ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.1_managed_spark_lightning_micro_etl_and_multi_engine/demo.py --print-plan

# 2. Run LIVE-OPT-IN local contract checks (prints explicit prerequisite notice for Spark batches)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.1_managed_spark_lightning_micro_etl_and_multi_engine/demo.py

# 3. Verify reference solution offline
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.1_managed_spark_lightning_micro_etl_and_multi_engine/solution.py --print-plan
```

## Official Documentation Links

- [Apache Spark support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/spark-support)
- [Apache Spark stored procedures over Lakehouse runtime catalog](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures)
- [Use Delta Lake tables with Apache Spark in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)
- [Apache Flink support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/flink-support)
- [Trino support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/trino-support)
- [BigQuery Storage API for open engines](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Lakehouse public datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Lightning Engine overview](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) · [Serverless Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine-serverless) · [Native Query Execution qualification (`run-nqe-tool`)](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
