# Lecture 05 — Multi-Engine Processing, Streaming, CDC & Gold Serving

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Lectures Hub](./README.md) · [Module 05 Index](../05_multi_engine_processing_streaming_and_serving/README.md) · [ADR 05](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Official References](../references/README.md)

## Chapter Objectives

By the end of this chapter you can:

1. Select the lowest-overhead processing engine for a given data volume, latency SLA, and governance contract—across BigQuery SQL, **Managed Service for Apache Spark** (with Lightning Engine), **Cloud Run Jobs** single-node micro-ETL (`PyIceberg`, `deltalake`, `DuckDB`), **Apache Flink**, and **Trino**.
2. Architect streaming and CDC ingestion into Google Cloud Lakehouse tables using **Pub/Sub** (`bigquery_config` targeting BigQuery Managed Iceberg tables, SMTs, and Cross-Cloud Import Topics), **Managed Service for Apache Kafka** + Connect + Schema Registry, **Dataflow `Managed.ICEBERG`** / **Apache Beam YAML**, **Datastream**, and database change streams.
3. Diagnose and eliminate the three canonical streaming incidents from **Break-It `#9`**: Datastream `blmtConfig` mode/region violations, Dataflow `autosharding=true` small-file fragmentation, and Kafka Connect `10 MiB` `AppendRows` batch overflows.
4. Combine operational database zero-ETL federation (`EXTERNAL_QUERY` and Spanner Data Boost), **BigQuery Continuous Queries**, and **Reverse ETL** without placing analytical scan load onto primary OLTP replicas.
5. Design sub-second Gold serving tiers over Native and Iceberg tables using **Materialized Views** (Smart Tuning), **Cross-Cloud Materialized View Replicas**, **BI Engine**, **`GEOGRAPHY`**, and **`JSON` `SEARCH INDEX`**, ready for semantic layers in Module `09`.

## 🧠 Intuition First: One Kitchen Pantry, Many Specialized Stations

Think of an enterprise Lakehouse like a busy restaurant with a single cold pantry (**Cloud Storage** plus the **Lakehouse runtime catalog** and **BigQuery Capacitor**) shared by five specialized stations. A pastry chef does not light a wood-fired pizza oven to melt 50 grams of butter, and a line cook does not carry ingredients across town to another warehouse between courses.

Yet legacy data platforms routinely repeat both mistakes. Teams spin up multi-node distributed Spark clusters just to ingest a `40 MB` daily partner drop—paying minutes of cluster startup overhead for seconds of actual CPU work—when a single-node **Cloud Run Job** running `DuckDB` and `PyIceberg` finishes in three seconds for fractions of a cent. Conversely, teams force stateful `1 GBps` Kafka event-time deduplication into scheduled batch SQL or let unconstrained streaming writers emit millions of `40 KB` Parquet files onto Cloud Storage, stalling every downstream BI query behind manifest parsing.

Open table metadata (`Project.Catalog.Namespace.Table`, or **`P.C.N.T`**) with **credential vending** solves the sharing problem. Every engine authenticates through the regional Iceberg REST catalog (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`), receives short-lived downscoped Cloud Storage tokens scoped to exact table paths, and commits atomic snapshot pointers under optimistic concurrency control. Your job as a Lakehouse architect is matching each workload's **bytes scanned**, **statefulness**, **freshness target**, and **file-size economics** to the right engine station.

> **Math Intuition Bridge:** Ground vectorized SIMD throughput, hash bucketing, and parallel partition sizing in [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [Hashing and Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Streaming Micro-Batch File Size

When a streaming sink commits Parquet files every $T$ seconds across $B$ active writer buckets under sustained compressed ingest rate $R_{\text{comp}}$ (in MB/s), the expected per-file size is:

$$S_{\text{file}} = \frac{R_{\text{comp}} \cdot T}{B}$$

Shortening the trigger $T$ improves end-to-end visibility latency, while raising $B$ increases writer parallelism—but either move shrinks $S_{\text{file}}$ proportionally. Whenever $S_{\text{file}}$ falls far below the `256 MB` Lakehouse coalesce target (for example, `39–100 KB` under unbounded autosharding), metadata planning dominates query time:

```python
# Expected compressed Parquet file size for a streaming Iceberg sink
ingest_mb_s, trigger_s, buckets = 200.0, 60.0, 64  # ~200 MB/s compressed from ~1 GB/s JSON
avg_file_mb = (ingest_mb_s * trigger_s) / buckets
print(f"Expected single-partition file size: {avg_file_mb:.2f} MB")
```

With sub-partitioning (e.g., hourly timestamps or multi-key skew across workers), each bucket writes roughly `~800 KB` per 60-second trigger in real 1 GBps JSON benchmarks—still requiring periodic coalesce compaction, yet an order of magnitude healthier than `39 KB` dynamic shards.

## Multi-Engine Compute Architecture

Choosing a batch or micro-batch engine depends on dataset scale, transformation complexity, language ergonomics, and catalog governance.

```mermaid
flowchart TB
    Q{"Input Size &<br/>Workload Shape?"}
    Q -- "SQL / BI / Governance-first<br/>(Any scale)" --> BQ["BigQuery Engine<br/>(Capacitor + Managed Iceberg +<br/>Iceberg REST Preview DML)"]
    Q -- "< 50 GB Single-Node<br/>Python / SQL Micro-ETL" --> CR["Cloud Run Jobs<br/>(PyIceberg / deltalake / DuckDB)"]
    Q -- "Multi-TB Distributed<br/>PySpark / Scala / ML" --> SP["Managed Service for Apache Spark<br/>(Lightning Engine: Gluten + Velox<br/>C4A Axion + DWS)"]
    Q -- "SQL-Triggered Spark<br/>Inside BQ Workflows" --> SPROC["Spark Stored Procedures<br/>(BigQueryMetastoreCatalog)"]
    Q -- "Sub-Second Stateful Stream<br/>& Federated OSS SQL" --> OSS["Apache Flink (or managedflink Beta)<br/>& Trino 481+ / 482+"]
```

### Managed Service for Apache Spark & Lightning Engine

**Managed Service for Apache Spark** replaces long-lived idle clusters with serverless batches and interactive sessions billed per Data Compute Unit (DCU). For thin Python clients, installing the optional `[spark-connect]` extra delegates every DataFrame plan over gRPC to a remote serverless runtime without installing a local JVM (`pyspark` or `py4j`). See the sibling [Apache Spark ML Workshop](../../apache-spark-ml/README.md) for dedicated Spark 4.x Connect and distributed ML deep dives.

Three levers govern Spark price-performance on Google Cloud:

1. **Lightning Engine (Apache Gluten + Meta Velox):** Replaces row-oriented JVM physical operators with C++ vectorized SIMD execution over columnar Arrow/Velox memory buffers. Before enabling it blindly, run the **Native Query Execution qualification tool** (`run-nqe-tool`) against Spark event logs to estimate the native-operator coverage fraction and catch JVM fallback operators (such as arbitrary Python row UDFs or unsupported expression modes).
2. **C4A Axion (Arm64) Compute:** Pairs Lightning Engine with Google's Arm-based Axion instances to raise performance-per-dollar on memory-bandwidth-bound scans and joins, provided container wheels and native dependencies ship `linux/arm64` artifacts.
3. **Dynamic Workload Scheduler (`DWS`):** Schedules elastic batch capacity for latency-tolerant or accelerator-backed runs, lowering compute cost relative to always-on reserved nodes.

| Platform Option | Operational Model | Auto-Scaling & Idle Cost | Lakehouse Catalog & Security | When to Choose |
| :--- | :--- | :--- | :--- | :--- |
| **Managed Service for Apache Spark** | Serverless batches & interactive sessions | Scales to zero; billed per active DCU-second | Regional Iceberg REST + credential vending (`GoogleAuthManager`), compute delegation via BigQuery Storage API | Default choice for new Spark ETL, feature pipelines, and notebook sessions |
| **Legacy GCE Dataproc (YARN)** *(comparison row)* | Customer-managed VMs, HDFS/YARN daemons, OS patching | Cluster autoscaler only; master nodes bill while idle | Supports Iceberg REST (`2.2.60+`, `2.3.10+`) and custom init actions | Only for legacy YARN/Hadoop configs, custom kernel modules, or specialized daemon migration windows |
| **Cloud Run Jobs Micro-ETL** | Ephemeral single-node containers (`PyIceberg`, `deltalake`, `DuckDB`) | Sub-second cold start; true zero idle cost | Direct regional Iceberg REST calls with `x-goog-user-project` and ADC | `< 50 GB` partner drops, API pagination, schema validation, lightweight Parquet-to-Iceberg loads |
| **Spark Stored Procedures** | `CREATE PROCEDURE ... OPTIONS (engine='SPARK')` inside BigQuery | Serverless Spark spawned on `CALL` | Runs via Spark Cloud resource connection (`BigQueryMetastoreCatalog`); requires `roles/bigquery.dataEditor` and `roles/storage.objectUser` on connection SA | Mixing SQL pipelines with focused PySpark transforms governed inside BigQuery |

### Multi-Engine Concurrency, Auth Split & Open Catalog Readers

Connecting heterogeneous engines to a single Iceberg table requires consistent catalog configuration and clear writer boundaries:

- **`rest.auth.type` Split:** Direct `spark-sql` / Iceberg `1.10+` configurations accept the shorthand `rest.auth.type = "google"`, whereas Managed Service for Apache Spark sessions configure the fully qualified class `rest.auth.type = "org.apache.iceberg.gcp.auth.GoogleAuthManager"`. Always pass `header.x-goog-user-project` so catalog API charges bill the caller's project, and `header.X-Iceberg-Access-Delegation = "vended-credentials"` when credential vending is active.
- **BigQuery Storage API Compute Delegation:** When Spark reads a BigQuery Native or BigQuery Managed Iceberg table via `.format("bigquery")`, reads stream over parallel Arrow gRPC streams through the [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api), preserving BigQuery column-level security, dynamic data masking, and row-level access policies identically across engines.
- **Delta Lake Interoperability:** Spark manages `_delta_log/` tables registered through the Lakehouse Hive catalog endpoint ([Delta Lake with Spark](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)), while BigQuery reads them as read-only external tables (without BigQuery CDC or Storage Read API). For unified multi-engine Iceberg reads without rewriting Parquet files, enable Delta UniForm.
- **Apache Flink & `managedflink` (Beta):** Open-source Flink integrates with the [Lakehouse Iceberg REST catalog](https://docs.cloud.google.com/lakehouse/docs/flink-support) for stateful streaming reads and snapshot commits. For teams preferring a fully managed Flink control plane on Google Cloud, **BigQuery Engine for Apache Flink** (`managedflink`, granted via `roles/managedflink.developer`, Beta) exposes managed Flink deployments integrated with BigQuery and Lakehouse storage.
- **Trino (`481+` & `482+`):** Connects directly via the [Iceberg REST catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/trino-support). On GCE clusters, Google authorization flows apply to `2.2` (`2.2.65+`) and `2.3` (`2.3.11+`)—not `3.0`. **Credential vending requires Trino `481+`**, and **Iceberg Views interoperability requires Trino `482+`**.
- **Public Iceberg Benchmarks (`US`):** Two read-only public warehouses let teams benchmark multi-engine scans with zero setup: `gs://lakehouse-public-data` (spanning namespaces including `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, and `geo_us_boundaries`) and `gs://biglake-public-nyc-taxi-iceberg` (`public_data.nyc_taxicab` and `public_data.nyc_taxicab_2021`). Always send `x-goog-user-project` and run read queries in `US`.
- **Graph-over-Iceberg Bridge:** Once entities and relationships reside in BigQuery Native or Iceberg tables, `CREATE PROPERTY GRAPH` defines a logical ISO GQL graph directly on top of relational/Iceberg tables with zero graph-database ETL copy (explored end-to-end in the sibling [BigQuery Graph Workshop](../../bigquery-graph/README.md)).

## Streaming Ingestion & Change Data Capture (CDC)

Streaming ingestion spans four Google Cloud primitives—ordered from lowest operational overhead (zero-compute subscriptions) to highest transformation flexibility (Dataflow stateful graphs).

### Pub/Sub Export Subscriptions, SMTs & Cross-Cloud Import Topics

A frequent architectural misconception is searching for a standalone Pub/Sub `IcebergConfig` resource. **Pub/Sub defines exactly three export subscription types**: `bigquery_config`, `bigtable_config` (Preview), and `cloud_storage_config`. Zero-compute streaming into Apache Iceberg works by pointing a **BigQuery subscription (`bigquery_config`)** directly at a **BigQuery Managed Apache Iceberg table** (`table_format = 'ICEBERG'`), storing Parquet in customer-owned Cloud Storage via the BigQuery Storage Write API (gRPC) with no Dataflow workers required.

- **CDC via Pub/Sub:** Enabling `use_topic_schema` (Avro/Protobuf) or `use_table_schema` (JSON)—never both simultaneously—on a primary-keyed target table allows messages carrying `_CHANGE_TYPE` (`UPSERT` or `DELETE`) and optional `_CHANGE_SEQUENCE_NUMBER` to apply streaming CDC updates directly.
- **Error-State Behavior:** Individual malformed messages can route to a dead-letter topic with `CloudPubSubDeadLetterSourceDeliveryErrorMessage`, whereas subscription-level errors (`PERMISSION_DENIED`, `NOT_FOUND`, `SCHEMA_MISMATCH`) pause delivery in the backlog up to `message_retention_duration` (default `7` days; range `10` minutes to `31` days).
- **Cloud Storage Subscriptions Contrast:** `cloud_storage_config` batches directly into GCS (`max_duration` `1–10` min, optional `max_bytes` `1 KB–10 GiB`, optional `max_messages >= 1,000`), but outputs **Text** (newline-delimited payload without metadata) or **Avro** only—never Parquet. When you need zero-compute Parquet in GCS, use a BigQuery subscription targeting a BigQuery Managed Iceberg table.
- **Single-Message Transforms (SMTs):** Configured via `message_transforms[]` on a topic (shared before storage) or subscription (isolated before delivery), capped at **5 SMTs** per resource with strictly single-message scope (no cross-message windowing):
  - **JavaScript UDF (`javascript_udf`):** Runs `function <name>(message, metadata)` to rewrite `data`/`attributes`, return `null` to drop/filter, or throw an error to NACK. Hard limits: **`<= 20 KB` code**, **`<= 500 ms` execution per message**, ECMAScript built-ins only, zero external network calls or library imports.
  - **AI Inference SMT (`ai_inference`):** Calls a Gemini Enterprise Agent Platform endpoint (such as `gemini-3.8-flash` for inline classification/enrichment). Hard limits: **max `1` AI Inference SMT** per topic or subscription, **`<= 60 s` timeout**, no private endpoints or async batching, **`<= 10 MB`** transformed message limit, and for export subscriptions the model region must match the destination BigQuery table or GCS bucket region.
- **Cross-Cloud & GCS Import Topics:** Pub/Sub natively pulls events without custom bridge fleets from five external sources: **`aws-kinesis`**, **`amazon-msk`**, **`azure-event-hub`**, **`confluent-cloud`**, and **`cloud-storage`**.

### Managed Service for Apache Kafka, Connect & Schema Registry

When existing producers speak the Kafka protocol, **Managed Service for Apache Kafka** runs in **KRaft mode only** (no ZooKeeper), deploys **equal resources across three zones** (1- and 2-zone topologies are unsupported), and does not expose raw JMX ports.

- **Managed Kafka Connect Constraints:** Requires a Managed Service for Apache Kafka cluster as its primary cluster, capped at **20 connectors per Connect cluster** and **200 tasks per connector**.
  - **`BigQuerySinkConnector`** (`com.wepay.kafka.connect.bigquery.BigQuerySinkConnector`): Streams into BigQuery Native and BigQuery Managed Iceberg tables. Set `queueSize` to avoid Connect worker OOMs. In `StorageWrite` mode, `AppendRows` enforces a **`10,485,760`-byte (`10 MiB`) per-batch cap**; oversized batches fail until `consumer.override.max.poll.records` (default `500`) is lowered.
  - **`GcsSinkConnector`** (`io.aiven.kafka.connect.gcs.GcsSinkConnector`): Writes `csv` (requires `ByteArrayConverter`), `json`, `jsonl`, or `parquet` (`JsonConverter` requires `schemas.enable=true`; `format.output.envelope=false` requires a single field in `format.output.fields`).
  - **MirrorMaker 2.0:** Combines `MirrorSourceConnector`, `MirrorCheckpointConnector` (offset sync), and `MirrorHeartbeatConnector` (connectivity probe requiring replication of the `heartbeats` topic). Crucially, the Connect cluster's **primary Managed Kafka cluster must be the target cluster**.
- **Managed Schema Registry:** Supports **`Avro` and `Protobuf` schemas only—NOT JSON Schema**. Authenticate converters via `value.converter.bearer.auth.credentials.source=GCP`.

### Dataflow `Managed.ICEBERG`, Apache Beam YAML & 1 GBps Benchmarks

For stateful streaming, event-time windowing, schema filtering, or direct writes into the **Lakehouse Iceberg REST catalog**, Dataflow provides **Managed I/O for Apache Iceberg** (Java Beam `2.58.0+`, Python Beam `2.61.0+`, BigQuery metastore `2.62.0+`, full CDC sync `2.77.0+`) and declarative **Apache Beam YAML** deployed via `gcloud dataflow yaml run <job> --yaml-pipeline-file=beam_pipeline.yaml` (as well as the `Kafka_To_Iceberg_Yaml` Flex Template).

Note the strict target split: write directly to Lakehouse Iceberg REST catalog tables via `Managed.write(Managed.ICEBERG)`, whereas **BigQuery Managed Iceberg tables** must be written via `BigQueryIO` (Storage Write API) into a pre-existing table. Also note that static `refreshAccessToken()` Bearer-token samples expire after 1 hour; production Beam `2.77.0+` pipelines configure `rest.auth.type` (`GoogleAuthManager` or `google`) with `uri: https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`.

Published Apache Beam `2.75.0` benchmarks (`1 GBps`, `~1M msg/s` JSON, `1,000` Kafka partitions, `e2-standard-4` workers, Streaming Engine, Horizontal Autoscaling, `60 s` trigger) reveal the exact latency-versus-file-size trade-off:

| Benchmark Pattern (`1 GBps` Sustained) | Compute & SECU | P50 / P95 / P99 Latency | Avg Parquet File Size & Operational Impact |
| :--- | :--- | :--- | :--- |
| **Kafka -> Iceberg Direct** (`map_only`, `autosharding=false`, `hash`, `bucket(id, 64)`) | `~450` vCPUs (`~110` workers), `~200` SECU/h | `~1.0 s` / `~7.4 s` / `~14.0 s` | **`~800 KB`**; bounded file count, modest compaction demand |
| **Kafka -> Iceberg via BigQuery Storage API** (`map_only`) | `~440` vCPUs (`~110` workers), `~180` SECU/h | `~1.0 s` / `~1.9 s` / **`~2.7 s`** | **Arbitrarily small files**; lowest P99 latency, needs scheduled `REWRITE DATA FILES` |
| **Kafka -> Iceberg Direct + `groupbykey`** (stateful batching) | `~520` vCPUs (`+16%`), `~300` SECU/h (`+50%`) | `~1.2 s` / `~5.5 s` / `~13.0 s` | **`~100 KB`**; extra shuffle state overhead without beating fixed bucketing |
| **Reverse: Iceberg -> Kafka** (append-only, exactly-once) | **`~30` vCPUs** (`~7` workers), `~0.2` SECU/h | N/A | Skips Parquet encoding and object-store metadata commit contention |

### Datastream, BigQuery `CHANGE HISTORY` & NoSQL/NewSQL Change Streams

- **Datastream (Serverless RDBMS & SaaS CDC):** Simultaneously backfills and streams DML from Oracle, MySQL, SQL Server, PostgreSQL/AlloyDB, MongoDB, Spanner, Salesforce, and ServiceNow into: (a) **BigQuery Native** (`Merge` upsert/delete default or `Append-only`), (b) **BigLake Iceberg (`blmtConfig`)**—**append-only only** and **strictly same-region** across connection, dataset, and bucket—or (c) **Cloud Storage** (Avro/JSON rotated by size, time, or schema).
- **BigQuery `CHANGE HISTORY` (`APPENDS` & `CHANGES`):** Built-in table-valued functions expose incremental row additions (`APPENDS(TABLE t, start_ts, end_ts)`) and full insert/update/delete deltas (`CHANGES(TABLE t, start_ts, end_ts)`) within the table's time-travel window, enabling downstream incremental materialization without external CDC log scrapers.
- **Firestore, Spanner & Bigtable Change Streams:** Operational Google Cloud databases emit native change streams (Spanner Change Streams, Bigtable Change Streams, Firestore Eventarc/exports) that feed Dataflow or Pub/Sub directly into Bronze Lakehouse tables without polling queries.

## Break-It `#9` Forensics: Three Compounding Streaming Traps

```mermaid
flowchart LR
    T1["Trap 1: Datastream blmtConfig<br/>Merge mode OR cross-region"] --> F1["Fix: Append-only + same-region<br/>+ downstream Silver dedup (QUALIFY)"]
    T2["Trap 2: Dataflow autosharding=true<br/>39-100 KB Parquet explosion"] --> F2["Fix: autosharding=false + hash<br/>+ bucket(id, 64) (~800 KB) + compact"]
    T3["Trap 3: Kafka Connect > 10 MiB<br/>AppendRows batch failure"] --> F3["Fix: Lower consumer.override.<br/>max.poll.records + set queueSize"]
```

1. **Why `blmtConfig` Rejects `Merge`:** BigQuery Managed Iceberg streams append immutable Parquet files through Datastream without running in-flight primary-key merge plans; place a scheduled Dataform incremental model or deduplicated Silver view (`QUALIFY ROW_NUMBER() OVER (PARTITION BY pk ORDER BY source_ts DESC) = 1`) behind Bronze.
2. **Why `autosharding=true` Hurts Readers:** Dynamic writer scaling multiplies parallel Parquet writers across transient traffic spikes, emitting `39–100 KB` files whose manifest entries inflate Iceberg snapshot JSON size and BigQuery/Spark/Trino file-open RPCs. Disabling autosharding with `distribution_mode: hash` and `bucket(id, 64)` bounds writer fan-out deterministically.
3. **Why `BigQuerySinkConnector` Hits `10 MiB`:** With the default `max.poll.records = 500`, wide JSON records averaging `25 KB` pack `12.5 MB` into a single `AppendRows` gRPC frame, exceeding the `10,485,760`-byte ceiling. Setting `max.poll.records = floor(0.8 * 10_485_760 / max_record_bytes)` reserves a `20%` envelope margin for serialization overhead.

## Operational Zero-ETL Federation, Continuous Queries & Reverse ETL

Not every operational join warrants a CDC replication pipeline. When an analyst enriches a small alert set with live order status, **`EXTERNAL_QUERY`** pushes a read-only SQL predicate into **AlloyDB**, **Cloud SQL**, or **Spanner**—or queries **Bigtable** via an external table—returning only filtered rows to BigQuery.

- **Isolating OLTP Traffic:** For Spanner, enable **Spanner Data Boost** so federated analytical scans run on independent, serverless compute nodes with near-zero impact on OLTP transaction latency. For Cloud SQL and AlloyDB, target dedicated **read replicas** (or AlloyDB columnar engine pools) rather than the primary writer.
- **Boundary Discipline:** *OLTP DBA tuning* (B-tree index filling, vacuum freezes, InnoDB buffer pools, transaction isolation locks) stays with operational database owners, while *Apigee and Application Integration* sit upstream as API gateways and SaaS event producers publishing normalized events onto Pub/Sub or Kafka rather than acting as analytical ETL engines.
- **BigQuery Continuous Queries:** Continuously running SQL statements read from `APPENDS(TABLE ...)` over BigQuery tables, optionally invoke Gemini Enterprise Agent Platform models (`gemini-3.8-flash` via remote model connections) for real-time triage or entity extraction, and stream outputs immediately via **Reverse ETL** (`EXPORT DATA` to **Pub/Sub**, **Bigtable**, or **Spanner**) to close operational loops in seconds.

## Gold Serving Physics: Materialized Views, Replicas, BI Engine, Geo & JSON

Once Silver facts are clean, Gold serving minimizes both **p95 query latency** and **bytes billed per dashboard click**:

1. **Materialized Views & Smart Tuning:** Pre-aggregated BigQuery Materialized Views automatically refresh incrementally (`enable_refresh = true`) and accept `max_staleness` intervals to blend cached speed with bounded freshness. **Smart Tuning** transparently rewrites ad-hoc queries against base tables (including **BigLake / Apache Iceberg** tables) to hit the materialized view without modifying BI SQL.
2. **Cross-Cloud Materialized View Replicas (Borderless Serving):** Materialize incremental query-ready subsets of remote S3 / Iceberg tables connected via BigQuery Cross-Cloud Connections so repeated BI dashboards hit local Google Cloud Capacitor storage instead of paying recurring cross-cloud egress fees (governed by Formula `#4`, `cross_cloud_egress_breakeven`).
3. **BI Engine:** Reserves in-memory vectorized columnar cache inside BigQuery (`us-central1`) to accelerate high-concurrency Looker, Connected Sheets, and SQL dashboard queries into the sub-second range without building external OLAP cubes.
4. **Geospatial (`GEOGRAPHY`) & Semi-Structured `JSON` `SEARCH INDEX`:** Native S2-indexed `GEOGRAPHY` columns evaluate `ST_CONTAINS`, `ST_DISTANCE`, and `ST_DWITHIN` over points and polygons (paired with the `US` public `geo_us_boundaries` dataset for standalone US boundary lookups), while `CREATE SEARCH INDEX` builds an inverted token index over `JSON` payloads so `SEARCH(payload_json, 'CAMP-1')` prunes non-matching files instead of scanning full string blobs.
5. **Semantic Layer Bridge (Preview of Module `09`):** Gold serving tables and materialized views enforce physical speed; **Looker LookML** and **dbt MetricFlow** sit directly above them to guarantee that `net_revenue_usd` and `active_customer_count` compute identically across dashboards, spreadsheets, and conversational AI agents.

## Medallion Placement & Trade-Off Comparison

| Serving / Ingestion Mechanism | Pure Physical | Copy-on-Write (`CLONE`/WAP) | Logical (Views / Federation) | Hybrid *(Recommended)* |
| :--- | :--- | :--- | :--- | :--- |
| **Streaming Landing (Pub/Sub, Kafka, Dataflow, Datastream)** | Immutable Bronze Parquet/Capacitor with WORM/append-only audit | WAP Iceberg branches isolate candidate batch backfills before swap | Not suitable for raw event retention (no replay buffer) | **Physical append-only Bronze** (Iceberg/BigQuery) preserving full replayability |
| **Operational Enrichment (`EXTERNAL_QUERY`)** | Replicate full OLTP DB via Datastream even for rare lookups | Snapshot clone of replicated Silver DB | Zero-copy live `EXTERNAL_QUERY` / Data Boost | **CDC for high-frequency joins; `EXTERNAL_QUERY` for low-volume point lookups** |
| **Gold BI Serving** | Separate physical aggregates rebuilt nightly (stale & high hop tax) | Zero-copy snapshot pins for period-close reporting | Unmaterialized SQL views (re-scans Silver on every click) | **Incremental Materialized Views + BI Engine + `JSON` `SEARCH INDEX` + LookML** |

## Review Questions & Worked Answers

**Q1. A team wants zero-compute streaming from Pub/Sub directly into Parquet files in Cloud Storage without managing Dataflow. Why does a Cloud Storage subscription fail this requirement, and what should they deploy instead?**
*Answer:* Pub/Sub's `cloud_storage_config` writes **Text** (newline-delimited payloads without metadata) or **Avro** only—never Parquet. Deploy a **BigQuery subscription (`bigquery_config`)** targeting a **BigQuery Managed Apache Iceberg table** (`file_format = 'PARQUET'`, `table_format = 'ICEBERG'`), which streams over the BigQuery Storage Write API directly into Parquet objects stored in the customer's Cloud Storage bucket.

**Q2. At `1 GBps` sustained Kafka ingestion, switching Dataflow `Managed.ICEBERG` from `autosharding=true` to `autosharding=false` with `bucket(id, 64)` increases P99 latency from `~3 s` to `~14 s` yet lowers total Lakehouse query cost. Why?**
*Answer:* With `autosharding=true`, dynamic writer scaling creates tiny `39–100 KB` Parquet files that multiply Iceberg manifest metadata and per-file GCS `GET` RPCs across every BigQuery, Spark, and Trino query. Fixed `bucket(id, 64)` hash distribution consolidates output to `~800 KB` files, sharply cutting planning overhead and immediate compaction frequency whenever downstream analytics tolerate ~14-second freshness.

**Q3. A Kafka Connect `BigQuerySinkConnector` job in `StorageWrite` mode fails intermittently when ingesting order payloads up to `32 KB` each using default settings. What parameter causes the failure and what safe value fixes it?**
*Answer:* Default `consumer.override.max.poll.records = 500` allows `500 * 32 KB = 16 MB` in a single `AppendRows` request, breaching the `10,485,760`-byte (`10 MiB`) `StorageWrite` batch ceiling. Applying a `20%` envelope safety margin yields `floor(0.8 * 10_485_760 / 32_768) = 256` (setting `200`–`250`) alongside a bounded `queueSize`.

**Q4. Can Managed Service for Apache Kafka's Schema Registry validate JSON Schema payloads, and which cluster must act as the primary cluster for MirrorMaker 2.0?**
*Answer:* No—Managed Schema Registry supports **Avro and Protobuf only** (not JSON Schema). For MirrorMaker 2.0, the Managed Kafka Connect cluster's **primary Managed Service for Apache Kafka cluster must be the target cluster**.

**Q5. When does a BigQuery query referencing `geo_us_boundaries` (in `gs://lakehouse-public-data`) fail if joined directly with `lakehouse_silver.shipments_geo`?**
*Answer:* It fails with a cross-location error because Borderless Lakehouse public datasets reside in multi-region **`US`**, whereas writable workshop tables reside in single-region **`us-central1`**. Keep public benchmark probes isolated in `US`, or materialize approved boundary subsets into `us-central1` before joining.

## Official Documentation References

- [Apache Spark support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/spark-support)
- [Apache Flink support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/flink-support)
- [Trino support in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/trino-support)
- [Apache Spark stored procedures over Lakehouse runtime catalog](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures)
- [Use Delta Lake tables with Apache Spark in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Change data capture in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/change-data-capture)
- [Lightning Engine overview](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) · [Serverless Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine-serverless) · [`run-nqe-tool` qualification](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool)
- [Pub/Sub BigQuery subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery) · [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt) · [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs)
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) · [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) · [Datastream overview](https://docs.cloud.google.com/datastream/docs/overview)
- [BigQuery change history](https://docs.cloud.google.com/bigquery/docs/change-history) · [BigQuery continuous queries](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction) · [BigQuery materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views) · [BI Engine overview](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
