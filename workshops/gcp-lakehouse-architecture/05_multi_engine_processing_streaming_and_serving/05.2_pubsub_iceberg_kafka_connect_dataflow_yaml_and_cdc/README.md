# Lesson 05.2 — Pub/Sub to Iceberg, Managed Kafka Connect, Dataflow Beam YAML & CDC (Break-It `#9`)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-OPT-IN` · **Break-It Lab:** `#9` · **Writable Region:** `us-central1`
**Navigation:** [Module 05 Index](../README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Previous: Lesson 05.1](../05.1_managed_spark_lightning_micro_etl_and_multi_engine/README.md) · [Next: Lesson 05.3](../05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/README.md) · [Lecture 05](../../lectures/05_multi_engine_processing_streaming_and_serving.md) · [ADR 05](../../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md)

## Overview & Learning Objectives

Streaming events and operational database mutations into an open Lakehouse introduces failure modes that never appear in nightly batch loads: small Parquet file fragmentation, gRPC batch-size overflows, append-only CDC constraints, and mismatched schema registries. This lesson covers the entire Google Cloud streaming and CDC ingest stack—**Pub/Sub** export subscriptions with **Single-Message Transforms (SMTs)** and **Cross-Cloud/GCS Import Topics**, **Managed Service for Apache Kafka** + Connect + Schema Registry, **Dataflow `Managed.ICEBERG` & Apache Beam YAML**, **Datastream**, **BigQuery `CHANGE HISTORY`**, operational **Change Streams**, and the **BigQuery Storage Write API**—culminating in **Break-It `#9`**.

After completing this lesson, you will be able to:

1. Build zero-compute streaming pipelines using a **Pub/Sub BigQuery subscription (`bigquery_config`)** targeting **BigQuery Managed Apache Iceberg tables** (including `_CHANGE_TYPE` CDC, inline JS UDF & AI Inference SMTs, and Cross-Cloud/GCS Import Topics), and explain why Cloud Storage subscriptions do not emit Parquet.
2. Operate **Managed Service for Apache Kafka** (KRaft-only, 3-zone), **Managed Kafka Connect** (`BigQuerySinkConnector`, `GcsSinkConnector`, `MirrorMaker 2.0`), and **Managed Schema Registry** (`Avro` and `Protobuf` only—not JSON Schema).
3. Author and tune declarative **Apache Beam YAML** pipelines (`beam_pipeline.yaml`, deployed with `gcloud dataflow yaml run`) using Beam `2.75.0` `1 GBps` benchmark settings (`autosharding: false`, `distribution_mode: hash`, `bucket(id, 64)`).
4. Pair **Datastream** (`Merge` vs. `blmtConfig`), **BigQuery `CHANGE HISTORY`** (`APPENDS`/`CHANGES`), and **Firestore / Spanner / Bigtable Change Streams** with clean Bronze-to-Silver deduplication.
5. Diagnose and remediate all three production faults in **Break-It `#9`**: Datastream `blmtConfig` append-only/same-region rejection, Dataflow `autosharding=true` `39–100 KB` small-file explosion, and Kafka Connect `10 MiB` `AppendRows` failure.

## 🧠 Intuition First: Postal Sorting vs. Loose Postcards

Imagine an airport mailroom shipping `1,000,000` postcards per second across the country. If every mail clerk puts each postcard in its own individual cardboard box and drives a separate van onto the runway, air traffic stalls—not because the postcards are heavy, but because counting, weighing, and checking in a million tiny boxes overwhelms the manifest desk.

Streaming writes into Apache Iceberg obey the same physics. Every Parquet file emitted by a streaming writer becomes an entry in an Iceberg manifest list stored in Cloud Storage. When dynamic writer autosharding spawns hundreds of concurrent writers on tight trigger intervals, average Parquet file size collapses to `39–100 KB`. Downstream queries in BigQuery, Spark, and Trino then spend seconds opening manifests and performing tiny object `GET` requests before scanning a single meaningful row. Conversely, bundling too many wide Kafka records into a single BigQuery Storage Write API `AppendRows` frame trips the **`10 MiB` (`10,485,760`-byte)** gRPC ceiling—like jamming too many bricks into one mailbag until the seam rips.

> **Math Intuition & Go Deeper:** Explore hash-bucket uniformity, parallel partition sizing, and streaming file-size economics in [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Safe Kafka Connect `max.poll.records`

Given the BigQuery Storage Write API `AppendRows` limit $L_{\text{batch}} = 10{,}485{,}760$ bytes (`10 MiB`), worst-case serialized record size $w_{\max}$ (bytes), and serialization-envelope safety factor $\alpha = 0.80$, bound `consumer.override.max.poll.records` by:

$$N_{\text{poll}} \le \left\lfloor \frac{\alpha \cdot L_{\text{batch}}}{w_{\max}} \right\rfloor$$

```python
# Prevent Kafka Connect 10 MiB AppendRows overflow for 32 KiB max JSON records
append_rows_cap = 10_485_760
max_record_bytes = 32_768
safe_poll_records = int((0.80 * append_rows_cap) // max_record_bytes)
print(f"Default 500 -> {500 * max_record_bytes:,} B (FAIL) | Safe max.poll.records={safe_poll_records}")
```

## Streaming & CDC Ingestion Architecture

```mermaid
flowchart LR
    subgraph IngestSources["Event & Database Sources"]
        Imp["Cross-Cloud & GCS Import Topics<br/>(aws-kinesis · amazon-msk · azure-event-hub<br/>confluent-cloud · cloud-storage)"]
        Kaf["Managed Kafka<br/>(KRaft · 3 Zones · Avro/Protobuf Reg)"]
        DB["RDBMS & SaaS Sources<br/>(Postgres/AlloyDB · MySQL · Oracle · SQL Server)"]
        NoSQL["Google Cloud DB Streams<br/>(Firestore · Spanner · Bigtable)"]
    end

    subgraph Pipelines["Zero-Compute & Managed Streaming"]
        PS["Pub/Sub bigquery_config<br/>(JS UDF <=20KB + 1 AI SMT)"]
        KC["Managed Kafka Connect<br/>(BigQuerySink / GcsSink / MM2)"]
        DF["Dataflow Managed.ICEBERG<br/>(Beam YAML · bucket(id, 64))"]
        DS["Datastream CDC<br/>(Native Merge · blmtConfig Append)"]
    end

    subgraph Sinks["us-central1 Lakehouse Sinks"]
        BQMI["BigQuery Managed Iceberg<br/>(Parquet in GCS · Storage Write API)"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(P.C.N.T · Credential Vending)"]
        CH["BigQuery CHANGE HISTORY<br/>(APPENDS / CHANGES TVFs)"]
    end

    Imp --> PS
    PS --> BQMI
    Kaf --> KC --> BQMI
    Kaf --> DF --> IRC
    DB --> DS --> BQMI
    NoSQL --> DF
    BQMI --> CH
```

## Core Streaming & CDC Patterns

### 1. Pub/Sub Zero-Compute Streaming to Iceberg, SMTs & Import Topics

- **No Separate `IcebergConfig` Type:** Pub/Sub provides exactly three export subscription configurations: **BigQuery (`bigquery_config`)**, **Bigtable (`bigtable_config`, Preview)**, and **Cloud Storage (`cloud_storage_config`)**. To stream into Apache Iceberg with zero Dataflow workers, point a **BigQuery subscription (`bigquery_config`)** at a **BigQuery Managed Apache Iceberg table** (`table_format = 'ICEBERG'`, `file_format = 'PARQUET'`). Pub/Sub writes batches directly through the **BigQuery Storage Write API (gRPC)** into Parquet files inside your customer-owned Cloud Storage bucket.
- **`_CHANGE_TYPE` CDC & Schema Rules:** Set `use_topic_schema` (Avro/Protobuf) OR `use_table_schema` (JSON)—never both—on a primary-keyed table to apply streaming `UPSERT` and `DELETE` CDC records via `_CHANGE_TYPE` (plus optional `_CHANGE_SEQUENCE_NUMBER`). If both `write_metadata` and `use_topic_schema` are enabled, topic schema fields must not collide with metadata names (`subscription_name`, `message_id`, `publish_time`, `attributes`, `ordering_key`, or camelCase variants). Unmappable types include Avro unions other than `[null, Type]` and Protobuf `oneof`.
- **Dead-Letter vs. Error-State Backlogs:** Individual undeliverable messages route to a dead-letter topic tagged with `CloudPubSubDeadLetterSourceDeliveryErrorMessage`. Subscription-level errors (`PERMISSION_DENIED`, `NOT_FOUND`, `SCHEMA_MISMATCH`) pause delivery in the backlog up to `message_retention_duration` (default `7` days; range `10` minutes to `31` days). Regional throughput quotas sit at `4 GB/s` (large), `800 MB/s` (medium), and `200 MB/s` (small).
- **Cloud Storage Subscription Contrast:** `cloud_storage_config` (`max_duration` `1–10` min, optional `max_bytes` `1 KB–10 GiB`, optional `max_messages >= 1,000`) writes **Text** (newline-delimited payload only, no metadata) or **Avro**—**never Parquet**. Use a BigQuery subscription targeting a BigQuery Managed Iceberg table whenever Parquet in GCS is required.
- **Single-Message Transforms (`pubsub_smt_config.yaml` & `pubsub_smt_enrich.js`):** Attached via `message_transforms[]` on a topic (shared before schema check) or subscription (isolated per consumer), capped at **5 SMTs** per resource with no cross-message windowing:
  - **JavaScript UDF (`javascript_udf`):** `function normalizeOrderCdc(message, metadata)` transforms payloads, drops messages by returning `null`, or NACKs by throwing an error. Limits: **`<= 20 KB` code**, **`<= 500 ms`/message**, ECMAScript built-ins only, zero external API calls or imports.
  - **AI Inference SMT (`ai_inference`):** Enriches JSON records inline using a Gemini Enterprise Agent Platform / Vertex AI self-deployed or regionally eligible endpoint. Limits: **max `1` AI Inference SMT**, **`<= 60 s` timeout**, no private endpoints or async batching, **`<= 10 MB`** output size, and endpoint region must match the export BigQuery table or GCS bucket region. **Global-vs.-Regional Routing Note:** Canonical `gemini-3.8-flash` routes to `global` (`resolve_model_location("gemini-3.8-flash") == "global"`), so `pubsub_smt_config.yaml` uses a regional Vertex AI endpoint placeholder (`projects/${PROJECT_ID}/locations/us-central1/endpoints/${VERTEX_ENDPOINT_ID}`) rather than placing `gemini-3.8-flash` under a regional `locations/us-central1/publishers/google/models/` path.
- **Cross-Cloud & GCS Import Topics:** Pull directly into Pub/Sub without self-managed connectors from **`aws-kinesis`**, **`amazon-msk`**, **`azure-event-hub`**, **`confluent-cloud`**, and **`cloud-storage`**.

### 2. Managed Service for Apache Kafka, Connect & Schema Registry

- **Cluster Invariants:** Runs strictly in **KRaft mode** (no ZooKeeper), requires **equal resources across three zones** (1- or 2-zone clusters unsupported), and does not expose JMX metrics.
- **Managed Kafka Connect Limits:** Requires a Managed Service for Apache Kafka cluster as its **primary cluster**, capped at **20 connectors per Connect cluster** and **200 tasks per connector**:
  - **`BigQuerySinkConnector`** (`com.wepay.kafka.connect.bigquery.BigQuerySinkConnector`): Supports BigQuery Native and BigQuery Managed Iceberg targets; set `queueSize` to avoid worker OOMs and keep `StorageWrite` `AppendRows` batches under **`10,485,760` bytes (`10 MiB`)**. Table-based schema mode (`schemas.enable=false`, `bigQueryPartitionDecorator=false`) requires an existing table and forbids dynamic schema updates.
  - **`GcsSinkConnector`** (`io.aiven.kafka.connect.gcs.GcsSinkConnector`): Outputs `csv` (requires `ByteArrayConverter`), `json`, `jsonl`, or `parquet` (`JsonConverter` requires `schemas.enable=true`; `format.output.envelope=false` requires a single entry in `format.output.fields`). Using `{{key}}` in `file.name.template` overwrites previous records per key.
  - **MirrorMaker 2.0:** Runs `MirrorSourceConnector`, `MirrorCheckpointConnector` (`__consumer_offsets` translation), and `MirrorHeartbeatConnector` (must replicate the `heartbeats` topic to verify lag). The Connect cluster's **primary Managed Kafka cluster must be the target cluster**.
- **Managed Schema Registry:** Validates **`Avro` and `Protobuf` only—NOT JSON Schema**. Configure converters with `value.converter.bearer.auth.credentials.source=GCP`.

### 3. Dataflow `Managed.ICEBERG`, Beam YAML & `1 GBps` Benchmarks

Deploy [`beam_pipeline.yaml`](./beam_pipeline.yaml) declaratively via:

```bash
gcloud dataflow yaml run lakehouse-kafka-iceberg-05-2 \
  --region=us-central1 \
  --yaml-pipeline-file=workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/beam_pipeline.yaml
```

Key architectural boundaries:
- Use `Managed.write(Managed.ICEBERG)` (Beam Java `2.58.0+`, Python `2.61.0+`, CDC `2.77.0+`) for **Lakehouse Iceberg REST catalog** tables; use **`BigQueryIO`** (Storage Write API) for **BigQuery Managed Iceberg tables** (table must pre-exist).
- Authenticate with `rest.auth.type: org.apache.iceberg.gcp.auth.GoogleAuthManager` (not static 1-hour `refreshAccessToken()` Bearer headers).

Published Apache Beam `2.75.0` benchmarks (`1 GBps`, `~1M msg/s` JSON, `1,000` Kafka partitions, `e2-standard-4`, Streaming Engine, Horizontal Autoscaling, `60 s` trigger):

| Pattern (`1 GBps`) | Compute & SECU | P50 / P95 / P99 Latency | Avg File Size & Tuning Takeaway |
| :--- | :--- | :--- | :--- |
| **Kafka -> Iceberg Direct** (`map_only`, `autosharding=false`, `hash`, `bucket(id, 64)`) | `~450` vCPUs, `~200` SECU/h | `~1.0 s` / `~7.4 s` / `~14.0 s` | **`~800 KB`**; balanced parallelism & file health |
| **Kafka -> Iceberg via BigQuery Storage API** (`map_only`) | `~440` vCPUs, `~180` SECU/h | `~1.0 s` / `~1.9 s` / **`~2.7 s`** | **Arbitrarily small files**; lowest P99, requires `REWRITE DATA FILES` |
| **Kafka -> Iceberg Direct + `groupbykey`** | `~520` vCPUs (`+16%`), `~300` SECU/h (`+50%`) | `~1.2 s` / `~5.5 s` / `~13.0 s` | **`~100 KB`**; higher shuffle/state cost |
| **Reverse: Iceberg -> Kafka** (append-only, exactly-once) | **`~30` vCPUs**, `~0.2` SECU/h | N/A | Avoids Parquet encoding & object-store commit overhead |

### 4. Datastream, BigQuery `CHANGE HISTORY` & Database Change Streams

- **Datastream:** Serverless backfill + ongoing DML CDC (Oracle, MySQL, SQL Server, PostgreSQL/AlloyDB, MongoDB, Spanner, Salesforce, ServiceNow) into BigQuery Native (`Merge` default or `Append-only`), BigLake Iceberg (**`blmtConfig`**—**append-only only** and **same-region**), or Cloud Storage (Avro/JSON).
- **BigQuery `CHANGE HISTORY`:** Built-in `APPENDS(TABLE t, start_ts, end_ts)` and `CHANGES(TABLE t, start_ts, end_ts)` TVFs expose incremental history within the table's time-travel retention window.
- **Firestore / Spanner / Bigtable Change Streams & Exports:** Consume native real-time streams (Spanner Change Streams, Bigtable Change Streams, Firestore Eventarc/scheduled exports) via Dataflow or Pub/Sub directly into Bronze Iceberg/BigQuery tables, using the **BigQuery Storage Write API** (`APPEND`/`COMMITTED`/`PENDING` streams) for high-throughput exactly-once commits.

## Break-It `#9`: Diagnose & Fix Three Streaming Incidents

| Incident | Broken Configuration | Observed Failure | Remediated Contract |
| :---: | :--- | :--- | :--- |
| **#9a** | Datastream `blmtConfig` with `write_mode="merge"` or dataset in `US` while bucket is in `us-central1` | Stream rejected: `blmtConfig` supports `append_only` exclusively and requires identical region for connection, dataset, and bucket | `write_mode="append_only"`, all three resources in `us-central1`, plus Silver `QUALIFY ROW_NUMBER()` deduplication (`demo.sql`) |
| **#9b** | Dataflow `WriteToIceberg` with `autosharding: true` and no fixed bucketing | Parquet fragments into `39–100 KB` files at `1 GBps`, causing severe Iceberg manifest planning lag across BigQuery/Spark/Trino | `distribution_mode: hash`, `autosharding: false`, `partition_fields: ["bucket(id, 64)"]`, `triggering_frequency_seconds: 60` (`beam_pipeline.yaml`) |
| **#9c** | `BigQuerySinkConnector` (`StorageWrite`) using default `max.poll.records = 500` on `32 KiB` messages | `AppendRows` frame reaches `16 MiB`, failing the `10,485,760`-byte (`10 MiB`) hard ceiling | Set `consumer.override.max.poll.records <= 256` (20% envelope headroom) and bounded `queueSize` |

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating `beam_pipeline.yaml`, Pub/Sub SMTs, Schema Registry formats, and running Break-It `#9` (`tags=["raises-exception"]` trap cell) |
| [`beam_pipeline.yaml`](./beam_pipeline.yaml) | Tuned Apache Beam YAML (`ReadFromKafka` -> `Filter` -> `MapToFields` -> `WriteToIceberg`, `autosharding: false`, `bucket(id, 64)`) |
| [`pubsub_smt_config.yaml`](./pubsub_smt_config.yaml) | Declarative Pub/Sub `bigquery_config` targeting BigQuery Managed Iceberg + JS UDF SMT + AI Inference SMT (regional Vertex AI endpoint placeholder; notes canonical `gemini-3.8-flash` uses `global`) + import topic specs |
| [`pubsub_smt_enrich.js`](./pubsub_smt_enrich.js) | Standalone ECMAScript JS UDF (`< 20 KB`, zero external calls) handling CDC normalization, null filtering, and throw-to-NACK |
| [`demo.py`](./demo.py) · [`exercise.py`](./exercise.py) · [`solution.py`](./solution.py) | Offline YAML/SMT/Schema-Registry validators and Break-It `#9` remediation verifier |
| [`demo.sql`](./demo.sql) · [`exercise.sql`](./exercise.sql) · [`solution.sql`](./solution.sql) | Primary-keyed BigQuery Managed Iceberg CDC table, `APPENDS`/`CHANGES` queries, and Datastream `blmtConfig` Silver deduplication |

```bash
# Offline plan + SQL/YAML/SMT contract checks ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/demo.py --print-plan

# Execute full LIVE-OPT-IN local artifact & Break-It #9 validation
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/demo.py
```

## Official Documentation Links

- [Change data capture in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/change-data-capture)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Pub/Sub BigQuery subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery)
- [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt)
- [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs)
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg)
- [Dataflow Job Builder — Save and load Beam YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml)
- [Datastream overview](https://docs.cloud.google.com/datastream/docs/overview)
- [BigQuery change history (`APPENDS` and `CHANGES`)](https://docs.cloud.google.com/bigquery/docs/change-history)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
