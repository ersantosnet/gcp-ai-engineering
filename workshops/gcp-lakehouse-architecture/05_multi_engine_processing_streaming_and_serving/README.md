# Module 05 — Multi-Engine Processing, Streaming, CDC & Gold Serving

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 05](../lectures/05_multi_engine_processing_streaming_and_serving.md) · [ADR 05](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md) · [Lectures Hub](../lectures/README.md) · [Architectures Hub](../architectures/README.md) · [Official References](../references/README.md)

An open Google Cloud Lakehouse separates durable storage (`gs://` Parquet, Apache Iceberg v2/v3, Delta Lake, and BigQuery Capacitor) from specialized execution engines so every workload uses the right compute model without duplicating data. Module `05` builds the full processing, ingestion, federation, and serving pipeline across four hands-on lessons—pairing cloud-native **Managed Service for Apache Spark** (Lightning Engine), lightweight **Cloud Run Jobs** micro-ETL, **Apache Flink**, and **Trino** with zero-compute **Pub/Sub** BigQuery-to-Iceberg streaming, **Managed Service for Apache Kafka Connect**, **Dataflow `Managed.ICEBERG` & Apache Beam YAML**, **Datastream CDC**, operational database zero-ETL federation, **BigQuery Continuous Queries**, **Cross-Cloud Materialized View Replicas**, **BI Engine**, **Geospatial (`GEOGRAPHY`)**, and **`JSON` `SEARCH INDEX`** serving.

> [!IMPORTANT]
> **Dual-Location & JVM-Free Discipline:** All writable workshop tables, Iceberg REST catalogs (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`), streaming sinks, and materialized views live in **`us-central1`**. Read-only Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) reside in **`US`** and are probed strictly as standalone read benchmarks—never joined directly against `us-central1` tables. Every Python script in this module runs inside the 100% JVM-free `uv` runtime (zero local Spark masters, zero `pyspark` or `py4j` required).

## End-to-End Multi-Engine, Streaming & Serving Topology

The diagram traces how batch, micro-ETL, streaming, CDC, and operational sources converge onto co-located `us-central1` Lakehouse storage and fan out to sub-second Gold serving consumers.

```mermaid
flowchart LR
    subgraph Sources["Upstream Sources & Producers"]
        App["Apps & APIs<br/>(Apigee / App Integration)"]
        Kafka["Managed Kafka (KRaft, 3 Zones)<br/>& Cross-Cloud Import Topics"]
        OLTP["Operational DBs<br/>(AlloyDB / Cloud SQL / Spanner / Bigtable)"]
        Pub["Read-Only US Public Iceberg<br/>(nyc_taxicab & geo_us_boundaries)"]
    end

    subgraph Ingest["Streaming, CDC & Processing Engines"]
        PS["Pub/Sub BQ Subscription<br/>(JS UDF & AI Inference SMTs)"]
        DF["Dataflow Managed.ICEBERG<br/>(Beam YAML, bucket(id, 64))"]
        DS["Datastream CDC<br/>(Merge vs blmtConfig Append)"]
        SP["Managed Spark + Lightning<br/>(C4A Axion / DWS / Stored Procs)"]
        CR["Cloud Run Jobs Micro-ETL<br/>(PyIceberg / deltalake / DuckDB)"]
        OE["Open Engines<br/>(Flink / managedflink / Trino 481+)"]
    end

    subgraph Storage["us-central1 Lakehouse Storage"]
        BQ["BigQuery Native &<br/>Managed Iceberg Tables"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(P.C.N.T + Credential Vending)"]
    end

    subgraph Serving["Gold Serving & Reverse ETL"]
        CQ["Continuous Queries &<br/>Reverse ETL (Pub/Sub / Bigtable)"]
        MV["Materialized Views &<br/>Cross-Cloud MV Replicas"]
        BI["BI Engine · GEOGRAPHY ·<br/>JSON SEARCH INDEX · LookML"]
    end

    App --> PS
    Kafka --> DF
    Kafka --> BQ
    OLTP --> DS
    OLTP -. "EXTERNAL_QUERY / Data Boost" .-> BQ
    PS --> BQ
    DS --> BQ
    DF --> IRC
    SP --> IRC
    CR --> IRC
    OE --> IRC
    Pub -. "Read-only US probes" .-> OE
    BQ --> CQ
    BQ --> MV
    IRC --> MV
    MV --> BI
```

## Lesson Progression

Two lessons (`05.1`, `05.2`) carry `LIVE-OPT-IN` because Spark batches, Managed Kafka clusters, Dataflow jobs, and Datastream streams provision optional billable compute, while two lessons (`05.3`, `05.4`) carry `LIVE-CORE` and execute directly against your seeded `us-central1` workshop tables.

| Lesson | Directory & Links | Exec Tag | Break-It | Core Production Artifacts & Topics |
| :---: | :--- | :---: | :---: | :--- |
| **05.1** | [`05.1_managed_spark_lightning_micro_etl_and_multi_engine`](./05.1_managed_spark_lightning_micro_etl_and_multi_engine/README.md) · [Notebook](./05.1_managed_spark_lightning_micro_etl_and_multi_engine/demo.ipynb) | `LIVE-OPT-IN` | — | Managed Spark + optional thin `[spark-connect]`, Legacy GCE Dataproc YARN comparison, Lightning Engine (`run-nqe-tool`, C4A Axion, `DWS`), Spark Stored Procedures over Lakehouse Catalog, Cloud Run Jobs micro-ETL (`PyIceberg`/`deltalake`/`DuckDB`), Flink (`managedflink` Beta pointer), Trino `481+`/`482+`, `US` public Iceberg benchmarks, `graph-iceberg` bridge |
| **05.2** | [`05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc`](./05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/README.md) · [Notebook](./05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/demo.ipynb) | `LIVE-OPT-IN` | **#9** | Pub/Sub `bigquery_config` to BigQuery Managed Iceberg (`_CHANGE_TYPE` CDC, JS UDF & AI Inference SMTs, GCS Text/Avro contrast, Cross-Cloud/GCS Import Topics), Managed Kafka Connect + Schema Registry (`Avro`/`Protobuf` only), Dataflow `Managed.ICEBERG` + `beam_pipeline.yaml` (1 GBps `autosharding=false` + `bucket(id, 64)` tuning), Datastream (`Merge` vs `blmtConfig`), `APPENDS`/`CHANGES`, Firestore/Spanner/Bigtable Change Streams, Storage Write API |
| **05.3** | [`05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl`](./05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/README.md) · [Notebook](./05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/demo.ipynb) | `LIVE-CORE` | — | Operational DB zero-ETL federation (`EXTERNAL_QUERY`: AlloyDB, Cloud SQL, Spanner Data Boost, Bigtable), OLTP DBA & Apigee/App Integration boundary rows, BigQuery Continuous Queries (`APPENDS` + `gemini-3.8-flash` enrichment), Reverse ETL to Pub/Sub, Bigtable, and Spanner |
| **05.4** | [`05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search`](./05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/README.md) · [Notebook](./05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/demo.ipynb) | `LIVE-CORE` | — | Materialized Views over BigQuery Native & BigLake/Iceberg (Smart Tuning), Cross-Cloud Materialized View Replicas (S3/Iceberg), BI Engine in-memory serving, Geospatial (`GEOGRAPHY` / `geo_us_boundaries`), Semi-Structured `JSON` `SEARCH INDEX`, LookML & dbt MetricFlow preview (bridging to Module `09`) |

## Break-It Lab `#9` Preview

Lesson `05.2` walks through three compounding streaming production incidents and verifies their fixes locally in Python and declaratively in `beam_pipeline.yaml`:

1. **Datastream `blmtConfig` Trap:** Attempting `Merge` mode or cross-region routing when targeting BigQuery Managed Iceberg tables fails because `blmtConfig` enforces **append-only** delivery and strict **same-region** co-location across the Datastream connection, BigQuery dataset, and Cloud Storage bucket.
2. **Dataflow `autosharding=true` Small-File Explosion:** Enabling dynamic writer autosharding at 1 GBps drops tail latency but fragments Parquet output into `39–100 KB` files, driving up scan planning latency across BigQuery, Spark, and Trino; fixing `autosharding: false` with `distribution_mode: hash` and `bucket(id, 64)` stabilizes files around `~800 KB`.
3. **Kafka Connect `10 MiB` `AppendRows` Cap:** Oversized `StorageWrite` micro-batches exceeding `10,485,760` bytes fail `BigQuerySinkConnector` commits until `consumer.override.max.poll.records` is sized downward against worst-case record width.

## Running Module `05` Offline & Live

Every lesson script supports `--print-plan` (alias `--dry-run`) at `\$0` with zero cloud credentials and `--sql-dry-run` for a free live BigQuery byte estimate.

```bash
# Offline plan & static SQL/YAML/SMT contract checks ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.1_managed_spark_lightning_micro_etl_and_multi_engine/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/demo.py --print-plan
```

## Companion Hubs & Sibling Workshop Bridges

- **Deep Reading:** [Lecture 05 — Multi-Engine Processing, Streaming, CDC & Gold Serving](../lectures/05_multi_engine_processing_streaming_and_serving.md) and [ADR 05 — Multi-Engine, Streaming CDC & Serving Decisions](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md)
- **Sibling Workshops:** [Apache Spark ML Workshop](../../apache-spark-ml/README.md) for deep Spark 4.x Connect, Lightning Engine Gluten/Velox profiling, and distributed ML; [BigQuery Graph Workshop](../../bigquery-graph/README.md) for full ISO GQL property graph traversal over Lakehouse tables
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [Hashing and Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## Official Documentation References

- [Apache Spark support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/spark-support)
- [Apache Flink support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/flink-support)
- [Trino support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/trino-support)
- [Apache Spark stored procedures over Lakehouse runtime catalog](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures)
- [Use Delta Lake tables with Apache Spark in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)
- [BigQuery Storage API for open engines](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Change data capture (CDC) in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/change-data-capture)
- [Lightning Engine for Managed Service for Apache Spark](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) · [Serverless Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine-serverless) · [Native Query Execution qualification (`run-nqe-tool`)](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool)
- [Pub/Sub BigQuery subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery) · [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt) · [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs)
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) · [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) · [Datastream overview](https://docs.cloud.google.com/datastream/docs/overview)
- [BigQuery change history](https://docs.cloud.google.com/bigquery/docs/change-history) · [BigQuery continuous queries](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction) · [BigQuery materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views) · [BI Engine overview](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
