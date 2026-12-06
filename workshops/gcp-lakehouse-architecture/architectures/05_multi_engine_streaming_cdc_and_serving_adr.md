# ADR 05 — Multi-Engine Processing, Streaming CDC & Gold Serving

**Status:** Accepted  
**Date:** 2026-12-05  
**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)  
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)  
**Scope:** [`05_multi_engine_processing_streaming_and_serving`](../05_multi_engine_processing_streaming_and_serving/README.md) (`05.1`–`05.4`)  
**Companion Reading:** [Lecture 05](../lectures/05_multi_engine_processing_streaming_and_serving.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [Architectures Hub](./README.md)

## Context

Enterprise Lakehouse platforms must simultaneously ingest sub-second event streams, replicate relational database DML, transform multi-terabyte batch datasets, process sub-50 GB partner micro-drops, enrich operational transactions with generative AI, and serve sub-second BI dashboards—all against a single governed copy of data stored in **`us-central1`** without forcing teams into one oversized compute engine or duplicating Parquet datasets across silos.

Without explicit architectural guardrails, four failure modes recur in production:

1. **Engine Over-Provisioning:** Launching distributed YARN/Spark clusters for small Python drops or writing custom Dataflow jobs where zero-compute Pub/Sub export subscriptions suffice.
2. **Small-File & Commit Contention:** Running streaming Iceberg sinks with dynamic autosharding (`39–100 KB` files) or oversized Kafka Connect batches (`> 10 MiB` `AppendRows` failures).
3. **CDC Contract Violations:** Assuming Datastream `blmtConfig` supports `Merge` upserts or cross-region replication, or treating Managed Kafka Schema Registry as a JSON Schema validator.
4. **OLTP & Cross-Location Blast Radius:** Running ad-hoc BI scans against primary transactional databases or joining read-only `US` public datasets directly against `us-central1` writable tables.

## Decision

We adopt a **six-part right-sized multi-engine, streaming, and Gold serving standard** rooted in the regional `us-central1` Lakehouse Iceberg REST catalog (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`) and BigQuery Managed Iceberg tables.

### D1. Right-Sized Batch & Micro-ETL Compute Tiering

- **Default SQL & Governed Warehouse Processing:** Execute declarative analytics, joins, and serving transformations inside **BigQuery** (enforcing `maximum_bytes_billed >= 52_428_800` [`50 MiB` floor, `100 MiB` default]).
- **Single-Node Micro-ETL (`< 50 GB`):** Run ephemeral **Cloud Run Jobs** using JVM-free **`PyIceberg`**, **`deltalake`**, or **`DuckDB`** against the regional Iceberg REST catalog (`x-goog-user-project` + credential vending).
- **Distributed PySpark / Scala / ML:** Standardize on **Managed Service for Apache Spark** (serverless batches and sessions; thin optional `[spark-connect]` client) with **Lightning Engine** (Apache Gluten + Meta Velox) gated by `run-nqe-tool` qualification, **C4A Axion** Arm64 sizing, and **Dynamic Workload Scheduler (`DWS`)** where latency-tolerant. Keep Spark Stored Procedures over `BigQueryMetastoreCatalog` for SQL-orchestrated Spark steps.
- **Open Engine Interoperability:** Expose single-copy Iceberg tables to **Apache Flink** (or **BigQuery Engine for Apache Flink** `managedflink`, `roles/managedflink.developer`, Beta) and **Trino** (`481+` for credential vending, `482+` for Iceberg Views). Enforce the `rest.auth.type` split (`"google"` for `spark-sql` vs. `"org.apache.iceberg.gcp.auth.GoogleAuthManager"` for Managed Spark sessions) and route BigQuery table reads via the **BigQuery Storage API** for policy-preserving compute delegation.

### D2. Zero-Compute Pub/Sub Streaming First, Before Managed Workers

- For stateless JSON/Avro/Protobuf streaming into Parquet/Iceberg, default to **Pub/Sub BigQuery subscriptions (`bigquery_config`)** targeting **BigQuery Managed Apache Iceberg tables** (no separate `IcebergConfig` exists), using `_CHANGE_TYPE` (`UPSERT`/`DELETE`) for primary-key CDC when required.
- Apply **Single-Message Transforms (SMTs)** strictly for stateless per-message normalization, filtering (`return null`), or single-record AI enrichment (max `5` SMTs total; JS UDF `<= 20 KB` / `<= 500 ms`; max `1` AI Inference SMT with `<= 60 s` timeout, `<= 10 MB` payload, matching export region).
- Use **Pub/Sub Cross-Cloud & GCS Import Topics** (`aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`, `cloud-storage`) before deploying custom bridge services.

### D3. Kafka Protocol, Connect & Schema Registry Guardrails

- Standardize Kafka workloads on **Managed Service for Apache Kafka** (KRaft-only, 3-zone equal distribution) paired with **Managed Schema Registry** enforcing **`Avro` or `Protobuf`** contracts (never JSON Schema).
- Size `BigQuerySinkConnector` `consumer.override.max.poll.records` below `floor(0.8 * 10_485_760 / max_record_bytes)` with explicit `queueSize` to prevent `10 MiB` `AppendRows` failures and worker OOMs.
- For **MirrorMaker 2.0**, always attach the Connect cluster to the **target** Managed Kafka cluster as its primary cluster and replicate the `heartbeats` topic to observe true end-to-end lag.

### D4. Declarative Dataflow Beam YAML & Fixed-Bucket Iceberg Tuning

- For stateful streaming, cross-message windows, or direct writes into the Lakehouse Iceberg REST catalog, deploy **Apache Beam YAML** (`gcloud dataflow yaml run`) over `Managed.ICEBERG` (or `Kafka_To_Iceberg_Yaml` Flex Template).
- Default high-throughput Kafka-to-Iceberg streams to **`distribution_mode: hash`**, **`autosharding: false`**, **`partition_fields: ["bucket(id, 64)"]`**, and **`triggering_frequency_seconds: 60`** (`~800 KB` average Parquet files at `1 GBps` in Beam `2.75.0` benchmarks), reserving `BigQueryIO` (Storage Write API) for sub-3-second P99 requirements on pre-existing BigQuery Managed Iceberg tables—paired with automated coalesce compaction.

### D5. Explicit CDC Landing Contracts & OLTP Isolation

- Use **Datastream** `Merge` mode for BigQuery Native targets and strictly **same-region `Append-only`** `blmtConfig` for BigQuery Managed Iceberg targets followed by Silver-tier deduplication (`QUALIFY ROW_NUMBER()`).
- Prefer **BigQuery `CHANGE HISTORY`** (`APPENDS`/`CHANGES`) for intra-warehouse incremental deltas and native change streams for **Firestore**, **Spanner**, and **Bigtable**.
- Restrict **`EXTERNAL_QUERY`** federation to low-volume live enrichments routed against **Spanner Data Boost** or dedicated AlloyDB/Cloud SQL read replicas. Run continuous real-time enrichment (`gemini-3.8-flash`) and **Reverse ETL** (`Pub/Sub`, `Bigtable`, `Spanner`) via **BigQuery Continuous Queries**.

### D6. Multi-Modal Gold Serving & Semantic Readiness

- Serve repeated Gold dashboards through **Materialized Views** (Smart Tuning + `max_staleness`) over Native and BigLake/Iceberg tables, **Cross-Cloud Materialized View Replicas** for hot borderless S3/Iceberg subsets, and **BI Engine** reservations for sub-second concurrency.
- Accelerate spatial joins with native S2-indexed **`GEOGRAPHY`** columns and accelerate semi-structured **`JSON`** point/token lookups with **`CREATE SEARCH INDEX`** (`SEARCH()`). Expose unified KPI definitions downstream through **Looker LookML** and **dbt MetricFlow** (Module `09`).

## Architecture Topology

```mermaid
flowchart TB
    subgraph Producers["Producers & External Brokers"]
        EXT["Cross-Cloud Streams<br/>(Kinesis / MSK / Event Hubs / Confluent)"]
        OLTP["Operational DBs<br/>(AlloyDB / Cloud SQL / Spanner / Bigtable)"]
        API["Upstream Gateways<br/>(Apigee / App Integration)"]
    end

    subgraph Control["Streaming, CDC & Compute Plane (us-central1)"]
        PS["Pub/Sub + Import Topics<br/>(JS UDF <=20KB & 1 AI SMT)"]
        MK["Managed Kafka (KRaft, 3 Zones)<br/>Schema Reg (Avro/Protobuf) + Connect"]
        DF["Dataflow Beam YAML<br/>(autosharding=false, bucket(id, 64))"]
        DS["Datastream<br/>(Native Merge / blmtConfig Append)"]
        SP["Managed Spark + Lightning<br/>(run-nqe-tool, Axion, DWS)"]
        CR["Cloud Run Jobs<br/>(PyIceberg / deltalake / DuckDB)"]
    end

    subgraph Data["Governed us-central1 Storage"]
        BQM["BigQuery Native &<br/>Managed Iceberg (Parquet in GCS)"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(biglake.us-central1.rep.googleapis.com)"]
    end

    subgraph Serve["Gold Serving & Operational Loop"]
        MV["Materialized Views &<br/>Cross-Cloud MV Replicas"]
        BIE["BI Engine + GEOGRAPHY +<br/>JSON SEARCH INDEX"]
        REV["Continuous Queries (gemini-3.8-flash)<br/>& Reverse ETL (Pub/Sub / Bigtable)"]
    end

    EXT --> PS
    API --> PS
    API --> MK
    OLTP --> DS
    OLTP -. "Data Boost / Read Replica" .-> BQM
    PS --> BQM
    MK -- "BigQuerySinkConnector (<=10 MiB)" --> BQM
    MK --> DF
    DF --> IRC
    DS --> BQM
    SP --> IRC
    CR --> IRC
    BQM --> MV --> BIE
    IRC --> MV
    BQM --> REV
```

## Rejected Alternatives

| Alternative Considered | Reason Rejected | Revisit Trigger |
| :--- | :--- | :--- |
| **Always-on Legacy GCE Dataproc (YARN)** | Master VMs bill while idle and teams absorb OS/YARN patching overhead compared to serverless Managed Spark. | Hard dependency on custom kernel modules or legacy HDFS/YARN daemons during staged migration. |
| **Pub/Sub Cloud Storage Subscriptions for Parquet Bronze** | `cloud_storage_config` outputs Text or Avro only; requires a secondary batch conversion hop to produce Parquet. | Downstream archive specifically mandates raw Avro or newline-delimited Text objects. |
| **Dataflow `autosharding=true` on Direct Iceberg Sinks** | Fragments Parquet into `39–100 KB` files at `1 GBps`, inflating Iceberg manifest planning across BigQuery, Spark, and Trino. | Ultra-low-volume streams (`< 5 MB/s`) with aggressive automated coalesce compaction and strict P99 targets. |
| **Direct `EXTERNAL_QUERY` on Primary OLTP Writers** | Analytical scans contend with transactional locks, CPU, and buffer pools on customer-facing databases. | Never permitted on primary writers; always use Spanner Data Boost or isolated read replicas. |
| **Static 1-Hour Bearer Tokens in Beam Iceberg Configs** | `refreshAccessToken()` header pins expire after 60 minutes, crashing long-running streaming jobs. | Never permitted in production; use `GoogleAuthManager` / `google` `rest.auth.type`. |

## Seven-Dimension Spine Placement

| Spine Dimension | Module `05` Architectural Commitment |
| :--- | :--- |
| **1. Storage & Format Physics** | Parquet + `zstd` compression, fixed `bucket(id, 64)` partitioning (`~800 KB` streaming files), scheduled `256 MB` coalesce compaction, `GEOGRAPHY` S2 indexing, `JSON` inverted `SEARCH INDEX`. |
| **2. Identity, Zero-Trust & FinOps** | Caller billing (`x-goog-user-project`), short-lived Iceberg **credential vending** (Trino `481+`, Spark, Flink, Cloud Run), SASL `OAUTHBEARER` (`GcpLoginCallbackHandler`) on Managed Kafka, `50 MiB` BigQuery billing cap floor, Lightning Engine + Axion + `DWS` FinOps. |
| **3. Medallion & Data Sharing** | Hybrid Medallion: physical append-only Bronze (Pub/Sub, Kafka, Dataflow, Datastream `blmtConfig`), deduplicated Silver, and Materialized View / BI Engine Gold products. |
| **4. Governance, Quality & Lineage** | BigQuery Storage API compute delegation enforces identical masking/CLS/RLS across BigQuery and Spark; Schema Registry (`Avro`/`Protobuf`) rejects malformed Kafka events at ingest; dead-letter topics preserve failed Pub/Sub payloads. |
| **5. Multi-Engine, Streaming & Serving** | Full spectrum from zero-compute Pub/Sub & Cloud Run micro-ETL to Managed Spark Lightning, Flink (`managedflink` Beta), Trino `481+`/`482+`, Dataflow Beam YAML, Continuous Queries, and Cross-Cloud MV Replicas. |
| **6. Orchestration, Borderless & Migration** | Beam YAML (`beam_pipeline.yaml`) feeds CI/CD and Composer/Dataform orchestration (Module `06`); Cross-Cloud Import Topics and Cross-Cloud MV Replicas align with Borderless Lakehouse federation (Module `07`). |
| **7. Semantics, AI, AgentOps & AIOps** | Inline Pub/Sub AI Inference SMT and BigQuery Continuous Queries pin canonical `gemini-3.8-flash` (`global` endpoint for batch/API, matching regional endpoint for Pub/Sub export SMTs); Gold views prepare for LookML/MetricFlow (Module `09`). |

## Hard Capacity Limits & Production Invariants

| Component | Verified Hard Limit / Invariant | Enforcement Control |
| :--- | :--- | :--- |
| **Pub/Sub BigQuery Subscription** | `use_topic_schema` and `use_table_schema` mutually exclusive; `4 GB/s` (large), `800 MB/s` (medium), `200 MB/s` (small) region quotas; error-state backlog held up to `31` days (default `7` days) | Config validation + DLQ + subscription backlog age alert |
| **Pub/Sub SMTs** | Max `5` SMTs/resource; JS UDF `<= 20 KB` & `<= 500 ms` (built-ins only); max `1` AI Inference SMT, `<= 60 s` timeout, `<= 10 MB` message, same region as export sink | CI validator checking `pubsub_smt_config.yaml` and `pubsub_smt_enrich.js` byte length |
| **Managed Kafka & Connect** | KRaft-only, `3` zones equal resources, no JMX; max `20` connectors/cluster, `200` tasks/connector; `AppendRows <= 10,485,760` bytes (`10 MiB`); Schema Registry `Avro`/`Protobuf` only | `max.poll.records` sizing formula + explicit `queueSize` + Schema Registry check |
| **Datastream `blmtConfig`** | Append-only only; same region for Datastream connection, BigQuery dataset, and GCS bucket | Pre-deploy validator rejecting `merge` or cross-region targets |
| **Dataflow `Managed.ICEBERG`** | Beam Java `2.58.0+` / Python `2.61.0+` (CDC `2.77.0+`); use `BigQueryIO` (not Managed I/O) for BigQuery Managed Iceberg tables; no dynamic table creation via `BigQueryIO` | `beam_pipeline.yaml` contract test asserting `autosharding: false` & `bucket(id, 64)` |
| **Trino & Spark Auth** | Trino credential vending `481+`, Iceberg Views `482+`; GCE Google auth on `2.2.65+` / `2.3.11+` (not `3.0`); Spark `2.2.60+` / `2.3.10+` | Version pins + `build_spark_iceberg_catalog_config` auth-mode helper |
| **Dual-Location & VPC-SC** | Writable plane strictly `us-central1`; read-only public datasets strictly `US`; VPC-SC disables Dataflow Vertical Autoscaling and requires perimeter coverage for `biglake`, `bigquery`, `storage`, `pubsub`, `managedkafka`, and `dataflow` | `detect_cross_location_join()` + Dry-Run VPC-SC validation |

## Consequences & Verification

- **Positive:** Eliminates redundant ETL copies across five compute engines, cuts idle cluster spend via serverless Spark and Cloud Run Jobs, prevents small-file degradation at `1 GBps`, and isolates OLTP production databases from analytical scans.
- **Trade-offs:** Fixed `bucket(id, 64)` direct Iceberg writes accept `~14 s` P99 latency (vs. `~2.7 s` via BigQuery Storage Write API), and Datastream `blmtConfig` append-only landing shifts primary-key deduplication into Silver SQL/Dataform layers.
- **Verification:** Validated offline via `05.1`–`05.4` `--print-plan` checks, `tools/bq_dry_run.py`, `05.2/beam_pipeline.yaml` & `pubsub_smt_config.yaml` schema assertions, and Break-It `#9` contract checks, plus guarded `LIVE-CORE` execution in `05.3` and `05.4` (`us-central1`, `>= 50 MiB` cost cap).

## Official Documentation References

- [Apache Spark support](https://docs.cloud.google.com/lakehouse/docs/spark-support) · [Apache Flink support](https://docs.cloud.google.com/lakehouse/docs/flink-support) · [Trino support](https://docs.cloud.google.com/lakehouse/docs/trino-support) · [Spark stored procedures](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures) · [Delta Lake with Spark](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api) · [Change data capture](https://docs.cloud.google.com/lakehouse/docs/change-data-capture)
- [Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) · [`run-nqe-tool`](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool) · [Pub/Sub BigQuery subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery) · [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt)
- [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs) · [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) · [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) · [Datastream overview](https://docs.cloud.google.com/datastream/docs/overview)
- [BigQuery change history](https://docs.cloud.google.com/bigquery/docs/change-history) · [BigQuery continuous queries](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction) · [BigQuery materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views) · [BI Engine](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
