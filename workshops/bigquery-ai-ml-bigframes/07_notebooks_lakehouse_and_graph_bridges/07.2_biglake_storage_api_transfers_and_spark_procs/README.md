# Lesson 07.2 — BigLake Tables, Storage API, Transfers & Serverless Spark Procedures

**Module:** [Module 07 — Notebooks, Lakehouse Storage, Spark Procedures & GraphRAG Bridges](../README.md)
**Industry Vertical:** Logistics Lakehouse Storage & Distributed Fleet Scoring (`bq_ai_workshop.logistics_shipments`, `gs://${GCS_BUCKET}/multimodal_samples/tabular/logistics_shipments.csv`)
**Runtime Contract:** Google Cloud BigQuery (`US`), BigLake External Tables (`Parquet`/`Avro`/`ORC`/`CSV`/`JSON`), BigQuery Storage Read/Write API (`google-cloud-bigquery-storage`), Serverless Apache Spark Stored Procedures (zero local-mode Spark), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 07](../../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [ADR 07](../../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [Cheatsheet 06](../../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Apache Spark ML Workshop](../../../apache-spark-ml/README.md)

## 💡 Why This Matters

Global logistics platforms store raw GPS pings, customs manifests, and carrier EDI drops across Cloud Storage in open file formats (`Parquet`, `Avro`, `ORC`, `CSV`, `JSON`) while running analytical SQL, Python ML, and distributed PySpark pipelines over the same data. Four engineering failure modes routinely inflate latency and cloud bills at the storage-compute boundary:

1. **Copy-Heavy Staging Sprawl & Ungoverned Buckets:** Granting analysts direct `roles/storage.objectViewer` on raw shipment buckets bypasses BigQuery column-level security, policy tags, and row-level filters—while duplicating files into native staging tables doubles storage charges.
2. **Legacy REST Pagination Instead of gRPC Arrow Streams:** Reading millions of shipment records into Python or PySpark via legacy REST `tabledata.list` serializes JSON row-by-row and exhausts memory, whereas the **BigQuery Storage Read API** (`BigQueryReadClient`) streams projected Arrow/Avro shards in parallel over gRPC.
3. **Blind Logical vs. Physical Storage Billing:** Leaving highly compressible tabular logs on logical billing instead of auditing `INFORMATION_SCHEMA.TABLE_STORAGE` and `TABLE_STORAGE_USAGE` forfeits up to `50%`–`70%` in storage savings once compression ratios exceed the `~2.0x` break-even mark.
4. **Single-Node Local Spark Anti-Patterns:** Prototyping PySpark on a single local JVM fails under organization policies and cannot consume BigLake vended credentials. BigQuery **Stored Procedures for Apache Spark** invoke Serverless Spark directly from GoogleSQL (`engine = 'SPARK'`) using a managed Spark connection and Private Google Access VPC (`enable_spark_network = true` in `infra/main.tf`).

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Create and query governed **BigLake External Tables** over Cloud Storage (`Parquet`, `Avro`, `ORC`, `CSV`, `JSON`) bound to a Cloud Resource Connection (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`), comparing BigLake governance against plain external tables and managed Cloud Storage / Blob Storage Transfers.
2. Stream column-projected, row-filtered Apache Arrow batches directly from BigQuery using the **BigQuery Storage Read API** (`google-cloud-bigquery-storage`) and understand how the **Storage Write API** accelerates high-throughput streaming ingestion.
3. Audit active vs. long-term logical and physical storage bytes via `INFORMATION_SCHEMA.TABLE_STORAGE*` and `TABLE_STORAGE_USAGE*` to make quantitative storage billing decisions.
4. Author Serverless Apache Spark Stored Procedures (`CREATE OR REPLACE PROCEDURE ... OPTIONS (engine = 'SPARK', ...)`) with typed `IN`/`OUT` parameters and route deep distributed Spark ML, Iceberg WAP, and Lightning Engine workloads to the [Apache Spark ML Workshop](../../../apache-spark-ml/README.md).

## 🧠 Intuition First

### Storage Read API Parallel Projection & Physical Billing Break-Even

- **What it does:** The BigQuery Storage Read API splits a table into $P$ parallel gRPC Arrow streams while pushing column projection ($\rho_{\text{cols}}$) and row filters ($\rho_{\text{rows}}$) directly into BigQuery storage servers before bytes cross the network. Simultaneously, `INFORMATION_SCHEMA.TABLE_STORAGE` exposes the exact logical-to-physical compression ratio $r$ so you can pick the lowest-cost storage billing model.
- **Why you care:** Streaming only `4` numeric columns out of `40` across `8` parallel gRPC Arrow streams shrinks wall-clock export latency by more than `20x` over REST JSON. On the storage side, BigQuery physical billing costs roughly twice as much per GiB as logical billing, so any dataset compressing above `2.0x` (common for columnar shipment logs) immediately cuts monthly storage spend.
- **Knob to turn:** Pass `selected_fields` and `row_restriction` into `ReadSession.table_modifiers`, set `max_stream_count` to match your worker concurrency, and monitor `SAFE_DIVIDE(active_logical_bytes, active_physical_bytes)` across datasets before toggling `storage_billing_model`.
- **Formula:**

$$T_{\text{read}} \approx \frac{B_{\text{raw}} \cdot \rho_{\text{cols}} \cdot \rho_{\text{rows}}}{P \cdot R_{\text{stream}}}, \qquad r_{\text{comp}} = \frac{B_{\text{logical}}}{B_{\text{physical}}}$$

- **Python intuition:**

```python
# Compare Storage Read API projection (4/40 cols, 25% rows, 8 gRPC streams) & compression ratio
raw_mb, col_frac, row_frac, streams, mb_per_s = 20_480.0, 4 / 40, 0.25, 8, 120.0
read_sec = (raw_mb * col_frac * row_frac) / (streams * mb_per_s)  # ~0.53 s
compression_ratio = 1_200.0 / 210.0  # 5.71x (> 2.0x physical billing break-even)
```

- **Worked example:** Exporting a `20 GiB` shipment ledger (`40` columns) filtered to delayed lanes (`25%` of rows) and `4` model features reduces transmitted payload to `512 MiB`, finishing in under `1` second over `8` Arrow streams. Meanwhile, checking `INFORMATION_SCHEMA.TABLE_STORAGE` shows `1,200 GiB` active logical vs. `210 GiB` active physical (`5.71x` compression), confirming physical storage billing reduces storage cost by roughly `65%`.
- **Go deeper:** [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md)

## Architecture & Lakehouse Interoperability Plane

```mermaid
flowchart TB
    subgraph GCS["Cloud Storage Open Lakehouse"]
        FMT["Parquet, Avro, ORC, CSV, and JSON Shipment Files"]
    end

    subgraph Ingest["Governed Ingestion and Federation"]
        BL["BigLake External Tables - Cloud Resource Connection IAM"]
        DTS["Cloud Storage and Blob Storage Transfers - Scheduled Loads"]
    end

    subgraph BQ["BigQuery Storage Engine - US"]
        NAT["Native Capacitor Tables - logistics_shipments"]
        META["INFORMATION_SCHEMA.TABLE_STORAGE and USAGE Views"]
        SAPI["Storage Read and Write API - Parallel gRPC Arrow Streams"]
    end

    subgraph Spark["Serverless Spark Compute Plane"]
        PROC["Spark Stored Procedures - engine=SPARK, Dedicated Spark Connection"]
        MLWS["Apache Spark ML Workshop - Iceberg WAP and Lightning Engine"]
    end

    FMT --> BL
    FMT --> DTS
    DTS --> NAT
    BL --> SAPI
    NAT --> SAPI
    NAT --> META
    SAPI --> PROC
    PROC -.->|"Deep Distributed Spark ML"| MLWS
```

### Open Format, Transfer & Spark Procedure Decision Guide

| Capability | Primary Mechanism | Governance & FinOps Trade-Off |
| :--- | :--- | :--- |
| **Zero-Copy Open Files** | BigLake External Tables (`WITH CONNECTION ... OPTIONS (format = 'PARQUET' \| 'AVRO' \| 'ORC' \| 'CSV' \| 'JSON')`) | Analysts need zero direct GCS bucket IAM; enforces BigQuery column masking and RLS uniformly over GCS files. |
| **Managed Scheduled Loads** | Cloud Storage Transfers (`cloud-storage-transfer`) & Blob Storage Transfers (`blob-storage-transfer`) | Ideal when low-latency native Capacitor reads, clustering, and BI Engine acceleration outweigh zero-copy federation. |
| **High-Speed Python / Spark I/O** | BigQuery Storage Read API (`BigQueryReadClient`, gRPC Arrow/Avro) & Storage Write API (`BigQueryWriteClient`) | Requires `roles/bigquery.readSessionUser` and `google-cloud-bigquery-storage`; avoids slow REST JSON pagination. |
| **Serverless Spark from SQL** | `CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS (engine = 'SPARK', ...)` | Requires a dedicated `SPARK`-type BigQuery connection and Private Google Access subnet (`enable_spark_network = true`); never uses local single-node JVM execution. |

### Serverless Spark Stored Procedure Reference Pattern

To execute PySpark directly from GoogleSQL without provisioning persistent clusters, bind a dedicated Spark-type BigQuery connection (distinct from a `CLOUD_RESOURCE` connection) and pass typed `IN`/`OUT` parameters:

```sql
-- Requires a SPARK-type BigQuery connection and PySpark script staged in GCS:
-- CREATE OR REPLACE PROCEDURE `${PROJECT_ID}.${BQ_DATASET}.demo_score_logistics_lanes`(
--   IN min_transit_hours FLOAT64,
--   OUT delayed_lane_count INT64
-- )
-- WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.bq_spark_conn`
-- OPTIONS (
--   engine = 'SPARK',
--   runtime_version = '2.2',
--   main_file_uri = 'gs://${GCS_BUCKET}/spark_procs/score_lanes.py'
-- )
-- LANGUAGE PYTHON;
```

For full Serverless Spark batch jobs, Iceberg Write-Audit-Publish (WAP), Gluten/Velox Lightning Engine tuning, and distributed Spark ML pipelines, continue directly in the companion [Apache Spark ML Workshop](../../../apache-spark-ml/README.md).

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Local Single-Node Spark** | Configuring a local JVM Spark master inside a cloud notebook or workflow | Violates enterprise IAM, VPC-SC, and BigLake credential vending. Always execute through Serverless Spark Stored Procedures (`engine = 'SPARK'`) or Managed Service for Apache Spark. |
| **Wrong Connection Type for Spark** | Binding a `CLOUD_RESOURCE` connection (`bq_ai_conn`) to `OPTIONS (engine = 'SPARK')` | BigQuery rejects `CLOUD_RESOURCE` connections on Spark procedures. Provision a dedicated `SPARK`-type BigQuery connection (plus PGA subnet when Org Policies disable default VPCs). |
| **Missing `readSessionUser` IAM** | Running `BigQueryReadClient.create_read_session()` without `roles/bigquery.readSessionUser` | Returns `403 PermissionDenied` or triggers silent REST fallback. Grant `roles/bigquery.readSessionUser` and verify `google-cloud-bigquery-storage` is installed. |
| **Plain External Table Over-Permissioning** | Creating `EXTERNAL TABLE` without `WITH CONNECTION` | Forces every query caller to hold raw GCS bucket permissions, defeating column-level security and data masking. Always attach a BigLake Cloud Resource Connection. |
| **Unbounded `SELECT *` on Parquet Lakes** | Scanning all columns in a wide GCS Parquet archive instead of projecting columns | Parquet is columnar; projecting only required columns reduces bytes read and speeds up both BigLake queries and Storage Read API Arrow streams. |
| **Region-Scoped `TABLE_STORAGE` `403 Access Denied`** | Querying `region-*.INFORMATION_SCHEMA.TABLE_STORAGE` without project/org-level `roles/bigquery.resourceViewer` | Region-wide `INFORMATION_SCHEMA.TABLE_STORAGE*` views require `roles/bigquery.resourceViewer` (org/project admin FinOps). Under least-privilege workshop IAM, use dataset-scoped `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` and `INFORMATION_SCHEMA.TABLE_OPTIONS` for live metadata audits. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook exporting `logistics_shipments` to GCS Parquet, creating governed BigLake CSV & Parquet tables, streaming Arrow batches via `BigQueryReadClient`, auditing dataset-scoped `INFORMATION_SCHEMA.TABLES` & `TABLE_OPTIONS`, and verifying Break-It guardrails |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed BigLake tables, Parquet export, dataset-scoped `INFORMATION_SCHEMA.TABLES`/`TABLE_OPTIONS` audit, commented org-admin `TABLE_STORAGE` reference, and commented Serverless Spark Stored Procedure template) |
| [`demo.py`](./demo.py) | Live-first Python runner combining BigLake SQL steps, live `BigQueryReadClient` gRPC Arrow stream projection, `--print-plan`, `--sql-dry-run`, and `bq_ai_lab.ledger` resource tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to create a BigLake Parquet table (`solution_biglake_shipments_parquet`) and classify dataset tables by storage plane (`EXTERNAL` vs. `BASE TABLE`) via `INFORMATION_SCHEMA.TABLES` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the BigLake DDL and Storage Read API Arrow projection TODOs are implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed objects so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution executing BigLake Parquet queries and `BigQueryReadClient` projected Arrow reads with assertions |

```bash
# 1. Inspect rendered BigLake SQL, Storage API spec, and Spark procedure contract offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.2_biglake_storage_api_transfers_and_spark_procs/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.2_biglake_storage_api_transfers_and_spark_procs/demo.py \
  --sql-dry-run

# 3. Execute live BigLake DDL, Storage Read API Arrow stream, and TABLE_STORAGE audit
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.2_biglake_storage_api_transfers_and_spark_procs/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Storage Architecture Overview | [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview) |
| Storage Best Practices | [Optimize BigQuery Storage](https://docs.cloud.google.com/bigquery/docs/best-practices-storage) |
| Create BigLake GCS Tables | [Create BigLake Tables for Cloud Storage](https://docs.cloud.google.com/bigquery/docs/create-cloud-storage-table-biglake) |
| Query BigLake GCS Data | [Query Cloud Storage Data Using BigLake](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-using-biglake) |
| External Data in Cloud Storage | [Introduction to External Data Sources in Cloud Storage](https://docs.cloud.google.com/bigquery/docs/external-data-cloud-storage) |
| Query GCS External Tables | [Query Cloud Storage Data](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-data) |
| Load, Transform & Export | [Introduction to Loading, Transforming, and Exporting Data](https://docs.cloud.google.com/bigquery/docs/load-transform-export-intro) |
| Load Parquet from GCS | [Loading Parquet Data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-parquet) |
| Load Avro from GCS | [Loading Avro Data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-avro) |
| Load ORC from GCS | [Loading ORC Data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-orc) |
| Load CSV from GCS | [Loading CSV Data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv) |
| Load JSON from GCS | [Loading JSON Data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-json) |
| Cloud Storage Transfer Overview | [Cloud Storage Transfers Overview](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer-overview) |
| Configure Cloud Storage Transfer | [Load Data with Cloud Storage Transfers](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer) |
| Blob Storage Transfer Intro | [Introduction to Blob Storage Transfers](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-intro) |
| Configure Blob Storage Transfer | [Load Data from Azure Blob Storage](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer) |
| Blob Transfer Parameters | [Blob Storage Transfer Configuration Parameters](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-parameters) |
| `INFORMATION_SCHEMA.TABLE_STORAGE` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage) |
| `TABLE_STORAGE_BY_FOLDER` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE_BY_FOLDER`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-folder) |
| `TABLE_STORAGE_BY_ORGANIZATION` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-organization) |
| `TABLE_STORAGE_USAGE` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE_USAGE`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage) |
| `TABLE_STORAGE_USAGE_BY_FOLDER` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE_USAGE_BY_FOLDER`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-folder) |
| `TABLE_STORAGE_USAGE_BY_ORGANIZATION` | [Query `INFORMATION_SCHEMA.TABLE_STORAGE_USAGE_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-organization) |
| Storage API Reference | [BigQuery Storage API Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/storage) |
| Storage API Client Libraries | [BigQuery Storage API Client Libraries](https://docs.cloud.google.com/bigquery/docs/reference/storage/libraries) |
| Storage API Code Samples | [BigQuery Storage API Samples](https://docs.cloud.google.com/bigquery/docs/reference/storage/samples) |
| Storage API RPC Index | [BigQuery Storage RPC API Reference](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc) |
| Storage RPC `v1` | [Storage API RPC `google.cloud.bigquery.storage.v1`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1) |
| Storage RPC `v1beta1` | [Storage API RPC `google.cloud.bigquery.storage.v1beta1`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta1) |
| Storage RPC `v1beta2` | [Storage API RPC `google.cloud.bigquery.storage.v1beta2`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta2) |
| Storage RPC `google.rpc` | [Common `google.rpc` Status Reference](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.rpc) |
| Troubleshoot Storage API | [Troubleshoot BigQuery Storage API Errors](https://docs.cloud.google.com/bigquery/docs/troubleshoot-storage-api) |
| Spark Stored Procedures | [Work with Stored Procedures for Apache Spark](https://docs.cloud.google.com/bigquery/docs/spark-procedures) |
| Connect BigQuery to Spark | [Create a Spark Connection in BigQuery](https://docs.cloud.google.com/bigquery/docs/connect-to-spark) |
| Use Apache Spark with BigQuery | [Use Apache Spark with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-spark) |
