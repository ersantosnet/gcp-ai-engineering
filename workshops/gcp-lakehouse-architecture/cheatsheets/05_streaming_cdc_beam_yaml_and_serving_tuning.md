# Cheatsheet 05 — Multi-Engine, Streaming CDC, Beam YAML & Gold Serving Tuning

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `05` (`05.1`–`05.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 05](../lectures/05_multi_engine_processing_streaming_and_serving.md) | [ADR 05](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Quick-reference engineering guide covering Managed Service for Apache Spark (Lightning Engine), JVM-free Cloud Run Jobs micro-ETL, Flink/Trino concurrency, Pub/Sub to Iceberg with SMTs, Managed Kafka, Dataflow `Managed.ICEBERG` & Beam YAML `1 GBps` tuning, Datastream CDC, operational DB Zero-ETL, and Gold serving accelerators.

## 1. Multi-Engine Compute Selector

Never force a single engine onto every workload. Match processing runtime to payload volume, language ecosystem, and latency SLO.

| Engine | Best-Fit Workload | Lakehouse Catalog Interop | Key Tuning & Constraints |
| :--- | :--- | :--- | :--- |
| **BigQuery SQL & Storage API** | Petabyte SQL ETL, star joins, BI serving, SQL AI | Native + BigQuery Managed Iceberg + `P.C.N.T` REST + Delta UniForm | Partition by date/timestamp (`<= 10,000` partitions), cluster up to `4` high-cardinality filter/join keys. |
| **Managed Service for Apache Spark** *(Serverless)* | Heavy PySpark/Scala distributed ETL, complex UDFs, Delta/Iceberg writes | Iceberg REST (`GoogleAuthManager` + Credential Vending) + BigQuery Spark Stored Procedures + optional thin `[spark-connect]` | Enable **Lightning Engine** (Apache Gluten + Meta Velox native C++ vectorized execution); qualify jobs first with **`run-nqe-tool`**; consider **C4A Axion** Arm instances and **Dynamic Workload Scheduler (`DWS`)** for batch cost savings. Never use local single-node Spark masters in production or workshop code. |
| **Cloud Run Jobs Micro-ETL** *(JVM-free)* | `< 10 GB` files, event-driven transforms, API ingestion | `PyIceberg`, `deltalake` (`delta-rs`), `DuckDB` over GCS + Iceberg REST | Zero JVM cold start (`~2s` startup), pay-per-second billing, ideal companion to Eventarc + Workflows (`06.4`). |
| **Apache Flink** | Sub-second stateful stream windows, CEP, streaming Iceberg upserts | Iceberg REST catalog (`flink-support`; managed option via `managedflink` Beta) | Size checkpoint intervals (`1`–`5 min`) to balance Iceberg freshness against small-file creation. |
| **Trino (`481+` / `482+`)** | Federated ad-hoc SQL across open Iceberg & external catalogs | Trino `481+` supports Lakehouse Credential Vending; Trino `482+` adds Iceberg Views (`trino-support`) | Keep coordinators/workers in same region (`us-central1`) as GCS warehouse. |
| **BigQuery Graph + Iceberg Bridge** | Multi-hop fraud, supply-chain, identity graphs over open tables | GQL property graphs declared over Iceberg/BigQuery Gold nodes & edges | See companion [BigQuery Graph Workshop](../../bigquery-graph/README.md). |

## 2. Streaming Ingestion & CDC Architecture Matrix

| Ingestion Path | Compute Overhead | Key Limits & Features | Break-It `#9` Trap & Fix |
| :--- | :---: | :--- | :--- |
| **Pub/Sub BigQuery -> Iceberg Subscription** | Zero-compute (fully managed) | Direct streaming write + `_CHANGE_TYPE` (`UPSERT`/`DELETE`) CDC; **Single Message Transforms (`SMTs`)**: max **`5` SMTs** per topic/sub, JS UDF **`<= 20 KB`** & **`<= 500 ms`**, max **`1` AI Inference SMT** (`60s` timeout). | Unbounded JS UDF loops or oversized payloads stall delivery — attach a Dead-Letter Topic (`DLT`) with `maxDeliveryAttempts`. |
| **Pub/Sub Cross-Cloud & GCS Import Topics** | Managed ingest | Native pulls from `aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`, and `cloud-storage`. | Avoid managing custom bridge VMs; scope IAM/WIF read credentials strictly to source stream ARN/topic. |
| **Managed Service for Apache Kafka** | KRaft, 3-zone HA | **Kafka Connect:** `BigQuerySinkConnector` (-> Iceberg), `GcsSinkConnector`, **`MirrorMaker 2.0`** (runs target-cluster-as-primary). **Schema Registry:** **`Avro` and `Protobuf` only** (no JSON Schema enforcement via registry). | **Break-It `#9`:** Individual records exceeding the **`10 MiB` Storage Write API `AppendRows` cap** fail sink batches — externalize large blobs to GCS using the Claim-Check pattern before publishing. |
| **Dataflow `Managed.ICEBERG` & Beam YAML** | Serverless streaming/batch (`gcloud dataflow yaml run`) | Declarative YAML pipeline (`ReadFromPubSub` / `ReadFromKafka` -> `WriteToIceberg`), automatic schema evolution & `triggering_frequency_seconds`. | **Break-It `#9`:** Leaving **`autosharding=true`** under high parallelism creates **`~39 KB` tiny Parquet files**! For the `1 GBps` reference benchmark, set **`autosharding=false`** + explicit **`bucket(id, 64)`** partitioning (`~800 KB`+ streaming chunks before compaction) and widen triggering intervals (`60s`–`300s`). |
| **Datastream CDC** | Serverless log-based CDC (Oracle, PostgreSQL, MySQL, SQL Server, Salesforce) | Two BigQuery modes: **`Merge`** (BigQuery Native upserts via PK) vs. **`blmtConfig`** (BigLake/Iceberg Managed Tables on GCS). | **Break-It `#9`:** `blmtConfig` is **append-only** (writes CDC log rows requiring downstream Silver dedup) and enforces **same-region** GCS + BigQuery co-location (`us-central1`). |
| **BigQuery `CHANGE HISTORY`** | Built-in SQL TVF | `APPENDS(TABLE t, start, end)` (insert-only) and `CHANGES(TABLE t, start, end)` (inserts/updates/deletes) within Time Travel window. | Retain checkpoint timestamps strictly inside the table's Time Travel window (`<= 7` days default). |
| **Firestore / Spanner / Bigtable Change Streams** | Native DB stream + Dataflow template | Capture operational NoSQL/NewSQL mutations with commit timestamps into Bronze Iceberg or BigQuery. | Configure retention window `>=` maximum planned pipeline maintenance outage. |

### Reference Beam YAML Streaming Snippet (`WriteToIceberg`)

```yaml
pipeline:
  type: chain
  transforms:
    - type: ReadFromPubSub
      config:
        subscription: "projects/${PROJECT_ID}/subscriptions/orders-events-sub"
        format: JSON
    - type: WriteToIceberg
      config:
        table: "medallion.bronze_orders_stream"
        catalog_name: "${LAKEHOUSE_CATALOG}"
        catalog_properties:
          type: "rest"
          uri: "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog"
          warehouse: "gs://${GCS_BUCKET}"
        triggering_frequency_seconds: 120
```

## 3. Operational DB Zero-ETL, Continuous Queries & Reverse ETL

| Pattern | Mechanism | Latency | Operational Guardrail |
| :--- | :--- | :--- | :--- |
| **Federated Zero-ETL (`EXTERNAL_QUERY`)** | BigQuery queries AlloyDB, Cloud SQL, Spanner (**Data Boost** isolated serverless compute), or Bigtable in place | Real-time read | Always enable **Spanner Data Boost** or target AlloyDB/Cloud SQL read replicas so analytical joins never contend with OLTP transactions. |
| **BigQuery Continuous Queries** | Long-running `EXPORT DATA` / `INSERT INTO` SQL jobs processing arriving rows continuously | Seconds | Pair with `AI.GENERATE` or Pub/Sub export for real-time fraud scoring, alerting, and event enrichment; requires dedicated Enterprise/Enterprise Plus reservation assignment. |
| **Reverse ETL** | `EXPORT DATA` / Continuous Query / BigQuery -> Pub/Sub, Bigtable, Spanner, or `FeatureOnlineStore` | Seconds to minutes | Export only **Gold certified** aggregates and enforce idempotent primary-key upserts at the serving sink. |

## 4. Gold Serving Acceleration & Specialized Indexes

| Accelerator | Target Pattern | How It Works | Tuning & Guardrail |
| :--- | :--- | :--- | :--- |
| **Materialized Views (over BigLake / Iceberg)** | Repeated aggregations, filters, pre-joins | **Smart Tuning** automatically rewrites base-table queries to hit the MV with zero app SQL changes. | Set `max_staleness` interval (`INTERVAL 15 MINUTE`) to bound freshness vs. refresh slot burn; monitor `enable_refresh = true`. |
| **Cross-Cloud MV Replicas** | High-QPS dashboards over borderless S3 / Iceberg sources | Periodically replicates an incrementally refreshed Gold MV into BigQuery storage inside `us-central1`. | Eliminates repeat cross-cloud egress fees for hot BI queries (see Formula #4 in Cheatsheet 07). |
| **BI Engine** | Sub-second Looker, Looker Studio Pro, Connected Sheets, Tableau dashboards | In-memory vectorized column cache attached to a BigQuery reservation/project location. | Reserve memory (`GiB`) strictly in the dataset's region (`us-central1`) and list priority preferred tables. |
| **Geospatial (`GEOGRAPHY`)** | Store catchment, fleet routing, `geo_us_boundaries` joins | Spherical WGS84 (`ST_GEOGPOINT`, `ST_DWITHIN`, `ST_CONTAINS`) + clustering directly on `GEOGRAPHY` column (`S2` spatial cell indexing). | Cluster on the `GEOGRAPHY` column to turn quadratic `ST_DWITHIN` cross-joins into pruned spatial lookups. |
| **`JSON` & `SEARCH INDEX`** | Semi-structured logs, clickstreams, IoT payloads, ticket text | Native columnar shredded `JSON` + `CREATE SEARCH INDEX ... ON tbl(ALL COLUMNS)` with `SEARCH(col, 'token')`. | Use `LOG_ANALYZER` for UUIDs/IPs/paths and `NO_OP_ANALYZER` for exact-token matching; avoid `LIKE '%term%'` full scans. |

```sql
-- Create a Smart-Tuned Materialized View with bounded staleness and a JSON search index
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.mv_daily_region_rev`
OPTIONS (enable_refresh = true, refresh_interval_minutes = 30, max_staleness = INTERVAL '1' HOUR)
AS
SELECT order_date, region_code, COUNT(*) AS order_cnt, SUM(amount_usd) AS gross_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
GROUP BY order_date, region_code;

CREATE SEARCH INDEX IF NOT EXISTS idx_events_payload
ON `${PROJECT_ID}.${BQ_DATASET}.bronze_events_json`(payload)
OPTIONS (analyzer = 'LOG_ANALYZER');
```

## Official Documentation

- [Spark Support](https://docs.cloud.google.com/lakehouse/docs/spark-support) · [Flink Support](https://docs.cloud.google.com/lakehouse/docs/flink-support) · [Trino Support](https://docs.cloud.google.com/lakehouse/docs/trino-support) · [Lakehouse Stored Procedures](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api) · [Lakehouse Change Data Capture](https://docs.cloud.google.com/lakehouse/docs/change-data-capture) · [Spark Delta Tables](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)
- [Managed Spark Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) · [Serverless Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine-serverless) · [`run-nqe-tool`](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool)
- [Pub/Sub BigQuery Subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery) · [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt) · [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs)
- [Dataflow Managed I/O for Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) · [Datastream Overview](https://docs.cloud.google.com/datastream/docs/overview)
- [BigQuery Continuous Queries](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction) · [Materialized Views](https://docs.cloud.google.com/bigquery/docs/materialized-views) · [BI Engine](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro) · [Change History](https://docs.cloud.google.com/bigquery/docs/change-history)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
