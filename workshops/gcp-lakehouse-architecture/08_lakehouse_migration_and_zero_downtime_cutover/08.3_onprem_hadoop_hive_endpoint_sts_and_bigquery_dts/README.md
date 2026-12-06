# Lesson 08.3 — On-Premises Hadoop, Hive Catalog Endpoint, STS & BigQuery DTS (Break-It `#14`)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-EXTERNAL` · **Break-It Lab:** `#14` · **Writable Region:** `us-central1`
**Navigation:** [<- Prev: 08.2](../08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/README.md) · [Module 08 Index](../README.md) · [Interactive Notebook](./demo.ipynb) · [Lecture 08](../../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [ADR 08](../../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) · [Next: 08.4 ->](../08.4_platform_cutover_blueprints_and_egress_tco_calculator/README.md)

Retiring an on-premises Hadoop, HDFS, Apache Hive, or Cloudera estate—or consolidating petabytes from AWS S3, Azure Blob / ADLS Gen2, Redshift, and Teradata—requires pairing reliable bulk transfer mechanics with a pragmatic metastore transition bridge and least-privilege IAM policy translation. This lesson covers the **Lakehouse Hive catalog endpoint** for legacy Parquet/ORC/Avro/Delta workloads, **Storage Transfer Service** (`tsop-agent` agent pools for POSIX/HDFS and event-driven S3 SQS / Azure Event Grid transfers), **BigQuery Data Transfer Service (DTS) & Cross-Cloud Transfer**, **Dataproc Metastore migration** (`gcloud beta metastore services migrations`), **external metastore migration**, and **Apache Ranger / HDFS ACL -> Google Cloud IAM** translation—culminating in **Break-It `#14`**: the event-driven Storage Transfer Service **deletion gap**.

## 🧠 Intuition First

Imagine synchronizing two libraries by subscribing to a postal card whenever the original library **buys** a new book or prints a **revised edition**. Within seconds, your branch shelves every new arrival without ever walking every aisle to recount the catalog. Now imagine the original library **shreds** ten recalled books under a privacy order—and the postal clerk does *not* mail cards for shredded books.

Your branch looks completely healthy, alerts stay green, and every new book shows up on time—yet readers keep checking out the ten shredded books. That is **exact** behavior of event-driven **Storage Transfer Service** listening to Amazon SQS or Azure Event Grid: object creations and overwrites copy in near real time, while **source object deletions never propagate**. For raw Parquet/ORC partition directories lacking a transaction log, deleted files become phantom rows that double-count revenue and break GDPR erasure—unless you schedule a periodic full-listing reconciliation sweep guarded by a deletion circuit breaker.

> **Math Intuition & Go Deeper:** Connect set-difference reconciliation, throughput queueing, and probabilistic verification to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

By completing this lesson, you will be able to:

1. Use the **Lakehouse Hive catalog endpoint** to onboard legacy Spark Parquet, ORC, Avro, and Delta Lake tables while designing around its Preview boundaries (no credential vending; read-only BigQuery Delta access).
2. Size and configure **Storage Transfer Service**—distinguishing agentless cloud-to-cloud transfers (S3, Azure Blob / ADLS Gen2 over TLS 1.3 or Cross-Cloud Interconnect) from containerized **`tsop-agent`** agent pools (HDFS/POSIX with Kerberos and pool-level MB/s throttling).
3. Plan **Dataproc Metastore (DPMS)** migrations (`gcloud beta metastore services migrations start`) and external Hive Metastore migrations into Lakehouse Hive or Iceberg REST catalogs.
4. Select **BigQuery Data Transfer Service (DTS) & Cross-Cloud Transfer** for Redshift, Teradata, S3, Azure Blob, Snowflake, and Databricks Unity Catalog metadata (`databricks_unity`).
5. Translate Apache Ranger, Hive `GRANT`, and HDFS POSIX ACLs into GCS Managed Folders, Lakehouse ACLs, BigQuery RLS, and `DataPolicy` v2 masking.
6. Reproduce and fix **Break-It `#14`**: close the SQS / Event Grid deletion gap with a circuit-broken periodic reconciliation sweep.

## Architecture: On-Premises & Multi-Cloud Bulk Ingestion

```mermaid
flowchart LR
    subgraph OnPrem["On-Prem Hadoop / Cloudera"]
        HDFS["HDFS / POSIX<br/>(Kerberos KDC + KMS)"]
        HMS["External Hive Metastore<br/>& Apache Ranger"]
    end

    subgraph ExtCloud["Multi-Cloud Sources"]
        S3["Amazon S3<br/>(+ SQS Notifications)"]
        AZ["Azure Blob / ADLS Gen2<br/>(+ Event Grid + Queue)"]
        EDW["Redshift / Teradata /<br/>Snowflake / Unity Meta"]
    end

    subgraph Transfer["Managed Transfer Plane"]
        POOL["STS tsop-agent Pool<br/>(Fault-Tolerant + MB/s Cap)"]
        EV["STS Event-Driven Sync<br/>(Creates & Overwrites ONLY)"]
        SWEEP["Periodic Reconciliation Sweep<br/>(Delete Sink-Only + 5% Breaker)"]
        DTS["BigQuery DTS &<br/>Cross-Cloud Transfer"]
        MM["Metastore Migration CLI<br/>(DPMS / External HMS)"]
    end

    subgraph Target["us-central1 Lakehouse Target"]
        GCS["Cloud Storage HNS + UBLA<br/>(Managed Folders IAM)"]
        HIVE["Lakehouse Hive Catalog Endpoint<br/>(Parquet / ORC / Avro / Delta)"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(Target Wave-2+ P.C.N.T)"]
        BQ["BigQuery Native &<br/>Knowledge Catalog"]
    end

    HDFS --> POOL --> GCS
    S3 --> EV --> GCS
    AZ --> EV
    S3 -. "Nightly / Pre-Cutover LIST" .-> SWEEP -. "Safe Prune" .-> GCS
    AZ -. "Nightly / Pre-Cutover LIST" .-> SWEEP
    HMS --> MM --> HIVE
    MM --> IRC
    EDW --> DTS --> BQ
    GCS --> HIVE
    HIVE -. "Gradual Modernization" .-> IRC
```

## Lakehouse Hive Catalog Endpoint: Formats, Types & Limitations

When retiring Cloudera, on-premises Hive, or self-managed Dataproc clusters, converting every ORC, Avro, and legacy Parquet table to Iceberg before shutting down hardware stretches timelines needlessly. The **Lakehouse Hive catalog endpoint** (Preview) offers a managed Hive-compatible metastore for Managed Service for Apache Spark ([About the Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore), [Use the Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore)):

| Dimension | Lakehouse Hive Catalog Endpoint (Transition Bridge) | Lakehouse Iceberg REST Catalog (Target Standard) |
| :--- | :--- | :--- |
| **Supported Table Formats** | Parquet, ORC, Avro, CSV/JSON, Spark-managed Delta Lake (`_delta_log/`) ([formats & types](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types)) | Apache Iceberg v2 (GA) & v3 binary deletion vectors (Preview) |
| **Credential Vending** | **Not supported** — Spark service accounts require explicit GCS / Managed Folder IAM ([limitations](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations)) | **Supported** — short-lived, table-scoped downscoped tokens |
| **BigQuery Interoperability** | Delta Lake tables are **read-only** in BigQuery (no BigQuery CDC, no Storage Read API) | Read (GA); DDL/DML & automated table management (Preview); `P.C.N.T` |
| **Cross-Region Managed DR** | Not supported on Hive endpoint | Supported (soft & hard failover) |
| **Knowledge Catalog Insights** | Supported (AI descriptions, relationship graphs, generated SQL) | Supported |

### Dataproc Metastore & External Metastore Migration

Migrate existing **Dataproc Metastore (DPMS)** instances directly into Lakehouse Hive or Iceberg REST catalogs ([Migrate Dataproc Metastore](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)):

```bash
gcloud beta metastore services migrations start legacy-dpms-service \
  --location=us-central1 \
  --hive-catalog=lakehouse_hive_catalog \
  --iceberg-catalog=lakehouse_catalog \
  --async
```

For self-managed on-premises Hive Metastore (MySQL/PostgreSQL backing store), Cloudera HMS, or AWS Glue ([External metastore migration](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration)):
1. Export DDL / catalog metadata inventory and scan for incompatible custom Java `SerDe`s or non-standard UDF JARs.
2. Rewrite `hdfs://nameservice/...` and `s3a://...` locations deterministically to `gs://<bucket>/...` in `us-central1`.
3. Transfer underlying objects with Storage Transfer Service, verifying checksum integrity.
4. Register tables in the Lakehouse Hive catalog endpoint (for ORC/Avro/Delta continuity) or adopt Iceberg directly via `register-table` / `IcebergAddFiles`.

## Storage Transfer Service: Agentless vs. `tsop-agent` Pools

All Storage Transfer Service transfers are parallelized, encrypted in transit with **TLS 1.3**, and include built-in checksum verification:

| Mode | Source Systems | Deployment & Auth | Scaling & Bandwidth Controls |
| :--- | :--- | :--- | :--- |
| **Agentless Cloud-to-Cloud** | Amazon S3, Azure Blob Storage, Azure ADLS Gen2 | No agents; IAM/federated identity, SAS tokens, Secret Manager; supports multi-container Azure & private **Cross-Cloud Interconnect** | Managed parallelism; preserves custom object metadata |
| **Agent-Based On-Premises (`tsop-agent`)** | POSIX file systems, Hadoop **HDFS** (NameNode, DataNodes, KMS, KDC) | Containerized `tsop-agent` workers in an **agent pool** on Linux or GKE; Kerberos, simple auth, or no auth | Start with `3` agents (POSIX) or up to `50%` of cluster nodes (HDFS); dynamic mid-job scaling; **pool-level MB/s cap**; auto-resume on restart |
| **Event-Driven Sync** | AWS S3 (**Amazon SQS**), Azure Blob/ADLS (**Event Grid + Storage Queues**), GCS (**Pub/Sub**) | Subscribes to object create/update notifications after initial batch seed | Low latency, avoids recurring `LIST` cost; **does NOT propagate deletions (Break-It `#14`)** |

## BigQuery Data Transfer Service (DTS) & Cross-Cloud Transfer

Use **BigQuery DTS** when migrating structured tables or automating recurring scheduled loads without building custom ingestion code:
- **Warehouse Migrations:** Managed schema extraction and parallel load pipelines for **Amazon Redshift**, **Teradata**, and **Snowflake** (paired with Batch SQL Translator from Lesson `08.1`).
- **Cloud Storage & SaaS Transfers:** Scheduled incremental loads from Amazon S3, Azure Blob Storage, Cloud Storage, and SaaS marketing/analytics feeds.
- **Metadata Connectivity:** Powers Knowledge Catalog Managed Connectivity for Databricks Unity Catalog (`dataSourceId: "databricks_unity"`).

## Apache Ranger, HDFS ACL & Hive Policy Translation

| Legacy Hadoop / Cloudera Policy | Google Cloud Lakehouse Equivalent | Migration Guardrail |
| :--- | :--- | :--- |
| HDFS directory ACLs (`/data/gold/finance`) | **GCS Managed Folders** (`gold/finance/`, requires UBLA; supports flat & HNS) | Remove inherited broad bucket `roles/storage.objectViewer` before enabling Iceberg credential vending |
| Ranger Hive database / table `SELECT` / `UPDATE` | Lakehouse ACLs (`roles/biglake.{viewer,editor,admin,metadataViewer}`) + BigQuery IAM | Use `etag` optimistic concurrency on `set-iam-policy` updates |
| Ranger row-filter expression (`region = 'US'`) | BigQuery **Row Access Policy** (`CREATE ROW ACCESS POLICY ... FILTER USING (...)`) | Single-org only; never manually assign `roles/bigquery.filteredDataViewer` |
| Ranger tag-based column masking / hash | Regional **Policy Tags** + **`DataPolicy` v2** (`SHA256`, `EMAIL_MASK`, `ALWAYS_NULL`) | Replicate taxonomies across regions via `taxonomies:import` and sync IAM separately |
| Kerberos keytabs & static IAM keys | Service Accounts + **Workload Identity Federation (WIF)** + **PAM JIT** | Zero static JSON service account keys |

## Break-It Lab `#14` — Storage Transfer Service Event-Driven Deletion Gap

### Failure Scenario

After seeding `gs://<bucket>/staging/s3_orders/` from Amazon S3, a team enables **event-driven STS** via Amazon SQS (`s3:ObjectCreated:*` and even `s3:ObjectRemoved:*`). Three days later:
1. Upstream S3 overwrites partition `dt=2026-06-02` with a brand-new UUID Parquet filename (`part-0002-new.parquet`) and deletes `part-0002-old.parquet`.
2. Upstream GDPR erasure deletes `part-0003-erased.parquet`.
3. Event-driven STS copies `part-0002-new.parquet` within seconds, **ignores both deletions**, and leaves `part-0002-old.parquet` and `part-0003-erased.parquet` active in GCS—inflating row counts, breaking `BIT_XOR` parity, and retaining erased PII!

### Safe Bandwidth & Reconciliation Math

Model the on-premises bulk seed transfer time with explicit headroom ($u \in (0, 1]$, e.g. `0.75` for link contention and checksum overhead):

$$T_{\text{hours}} = \frac{D_{\text{TiB}} \cdot 1024^2}{B_{\text{MB/s}} \cdot u \cdot 3600}$$

```python
transfer_hours = (50.0 * 1024 * 1024) / (500.0 * 0.75 * 3600)  # 50 TiB at 500 MB/s (75% eff.) -> ~38.8 h
```

Close Break-It `#14` with a **two-layer remediation**:
1. Run event-driven STS (SQS / Event Grid) for low-latency creations/updates.
2. Schedule a periodic **batch reconciliation sweep** (`delete_objects_unique_in_sink: true`) nightly and immediately before cutover—guarded by a **deletion blast-radius circuit breaker** (`max_delete_ratio = 0.05`). If candidate sink-only deletions exceed `5%` of sink objects (e.g., an accidental empty prefix filter or credential drop), abort automatically and page the migration operator instead of wiping the target bucket!

## Hands-On Lab Files

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook with `tags=["raises-exception"]` Break-It `#14` deletion-gap reproduction, reconciliation circuit breaker, `tsop-agent` sizing, and Ranger-to-IAM translator |
| [`demo.py`](./demo.py) | CLI contract validator (`--print-plan`, `--sql-dry-run`, default `LIVE-EXTERNAL` validation with explicit external-environment prerequisite notice) |
| [`demo.sql`](./demo.sql) | Object-inventory reconciliation SQL flagging sink-only phantom objects and enforcing a `5%` deletion blast-radius gate |
| [`exercise.py`](./exercise.py) · [`exercise.sql`](./exercise.sql) | Implement `reconcile_sts_event_driven_sink()` (detect phantom deletes + trip safety circuit breaker) and complete the reconciliation threshold SQL |
| [`solution.py`](./solution.py) · [`solution.sql`](./solution.sql) | Complete reference solution handling phantom-delete detection, circuit-breaker halts, and safe pruning plans |

```bash
# Offline plan & SQL guardrail check ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/demo.py --print-plan
```

## Official Documentation References

- [About the Lakehouse Hive catalog endpoint for Apache Spark](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore)
- [Use the Lakehouse Hive catalog endpoint with Apache Spark](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore)
- [Supported formats and data types in the Lakehouse Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types)
- [Limitations of the Lakehouse Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations)
- [Migrate from Dataproc Metastore to Lakehouse runtime catalog](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)
- [Migrate from an external metastore to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration)
- [Storage Transfer Service overview](https://docs.cloud.google.com/storage-transfer/docs/overview)
- [BigQuery Data Transfer Service overview](https://docs.cloud.google.com/bigquery/docs/dts-introduction)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
