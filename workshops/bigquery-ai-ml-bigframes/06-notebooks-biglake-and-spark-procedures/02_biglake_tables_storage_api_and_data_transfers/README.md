# Sub-Module 06.2: BigLake Managed/External Tables, Apache Iceberg & Storage Read/Write API

> **Module:** [`06-notebooks-biglake-and-spark-procedures`](../README.md)  
> **NotebookLM Source:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

---

## 1. Executive Summary

Govern multi-cloud and open-format Parquet/Apache Iceberg tables on Cloud Storage using BigLake with fine-grained row-level and column-level security, and stream high-throughput Arrow/Avro record batches via the BigQuery Storage Read and Write APIs.

---

## 2. System Architecture & Execution Flow

```mermaid
flowchart LR
    A["Cloud Storage Bucket<br/>gs://my-lakehouse/iceberg/"] --> B["Cloud Resource Connection<br/>us.lakehouse-conn"]
    B --> C["BigLake / Apache Iceberg Table<br/>Row & Column Security + Metadata Cache"]
    C --> D["BigQuery SQL & AI Functions<br/>(Zero-Copy Lakehouse Queries)"]
    C --> E["BigQuery Storage Read API<br/>Parallel gRPC Apache Arrow Streams"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Why BigLake Over Standard External Tables?
Standard GCS External Tables require granting every querying user raw `roles/storage.objectViewer` access on the underlying Cloud Storage bucket, bypassing table-level security.
**BigLake Tables** delegate storage access to a **Cloud Resource Connection Service Account**:
- Users only need BigQuery table permissions (`roles/bigquery.dataViewer`) and **never** receive direct GCS bucket access.
- Supports **Row-Level Security Policies (`CREATE ROW ACCESS POLICY`)**, **Column-Level Policy Tags / Data Masking**, and **Metadata Caching (`max_staleness`)** for sub-second file listing performance.

### 2. BigLake Managed Tables for Apache Iceberg
- BigQuery supports native **BigLake Managed Tables for Apache Iceberg**, storing open-format Parquet data and Iceberg metadata snapshots in your GCS bucket (`TABLE_FORMAT = 'ICEBERG'`, `STORAGE_URI = 'gs://...'`) with full ACID DML (`INSERT`, `UPDATE`, `DELETE`, `MERGE`) interoperability with Spark and Trino.

### 3. BigQuery Storage Read & Write APIs (Apache Arrow / Avro over gRPC)
- **Storage Read API:** Replaces REST `tabledata.list` pagination with parallel gRPC streams (`ReadRows`) serialized in **Apache Arrow** or **Avro**, achieving 10x–50x faster dataframe and ML training ingestion.
- **Storage Write API:** Provides high-throughput streaming ingestion with **exact-once delivery semantics** via committed/pending stream offsets.

---

## 4. Hands-On Files in This Sub-Module

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive BigQuery Studio / Colab Enterprise notebook (`%%bigquery` + Python + Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated BigQuery GoogleSQL script for `BigLake Managed/External Tables, Apache Iceberg & Storage Read/Write API`. |
| [`demo.py`](./demo.py) | Python CLI runner supporting `--dry-run` (offline validation) and `--live --project <PROJECT_ID>`. |
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on lab exercise with `TODO` blocks and complete reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Introduction to BigLake Tables](https://docs.cloud.google.com/bigquery/docs/biglake-intro) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Create BigLake Tables on Cloud Storage](https://docs.cloud.google.com/bigquery/docs/create-cloud-storage-table-biglake) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigLake Managed Tables for Apache Iceberg](https://docs.cloud.google.com/bigquery/docs/iceberg-tables) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Metadata Caching for BigLake Performance Optimization](https://docs.cloud.google.com/bigquery/docs/metadata-caching) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Storage Read API Overview (Arrow & Avro)](https://docs.cloud.google.com/bigquery/docs/reference/storage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Storage Write API Overview (Exact-Once Streaming)](https://docs.cloud.google.com/bigquery/docs/write-api) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Row-Level Security on BigQuery & BigLake Tables](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Column-Level Security & Dynamic Data Masking](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Best Practices Storage](https://docs.cloud.google.com/bigquery/docs/best-practices-storage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Blob Storage Transfer](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Blob Storage Transfer Intro](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-intro) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Blob Storage Transfer Parameters](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-parameters) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Cloud Storage Transfer](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Cloud Storage Transfer Overview](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer-overview) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — External Data Cloud Storage](https://docs.cloud.google.com/bigquery/docs/external-data-cloud-storage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage By Folder](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-folder) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage By Organization](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-organization) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage Usage](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage Usage By Folder](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-folder) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Information Schema Table Storage Usage By Organization](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-organization) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Loading Data Cloud Storage Avro](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-avro) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Loading Data Cloud Storage Csv](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Loading Data Cloud Storage Json](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-json) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Loading Data Cloud Storage Orc](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-orc) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Loading Data Cloud Storage Parquet](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-parquet) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Omni Azure Export Results To Azure Storage](https://docs.cloud.google.com/bigquery/docs/omni-azure-export-results-to-azure-storage) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Query Cloud Storage Data](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-data) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Query Cloud Storage Using Biglake](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-using-biglake) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Libraries](https://docs.cloud.google.com/bigquery/docs/reference/storage/libraries) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc/Google](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc/Google.Cloud.Bigquery.Storage.V1](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc/Google.Cloud.Bigquery.Storage.V1Beta1](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta1) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc/Google.Cloud.Bigquery.Storage.V1Beta2](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta2) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Reference/Storage/Rpc/Google.Rpc](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.rpc) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
