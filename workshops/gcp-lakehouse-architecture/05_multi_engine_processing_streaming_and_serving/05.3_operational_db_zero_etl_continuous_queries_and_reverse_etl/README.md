# Lesson 05.3 — Operational DB Zero-ETL Federation, Continuous Queries & Reverse ETL

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Canonical Model:** `gemini-3.8-flash` (`global`)
**Navigation:** [Module 05 Index](../README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Previous: Lesson 05.2](../05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/README.md) · [Next: Lesson 05.4](../05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/README.md) · [Lecture 05](../../lectures/05_multi_engine_processing_streaming_and_serving.md) · [ADR 05](../../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md)

## Overview & Learning Objectives

Analytical data becomes far more valuable when it connects cleanly in both directions with operational systems: reading fresh transactional state without unnecessary CDC pipelines, reacting continuously as events arrive, and pushing AI-enriched decisions back into applications in seconds. This lesson builds that closed operational loop in **`us-central1`** using **BigQuery Zero-ETL Federation (`EXTERNAL_QUERY`)**, **BigQuery Continuous Queries** with **`gemini-3.8-flash`** enrichment, and **Reverse ETL** to **Pub/Sub**, **Bigtable**, and **Spanner**.

After completing this lesson, you will be able to:

1. Choose between **CDC replication** (Lesson `05.2`) and **Zero-ETL Federation** (`EXTERNAL_QUERY` across **AlloyDB**, **Cloud SQL**, **Spanner Data Boost**, and **Bigtable** external tables) without overloading transactional primary writers.
2. Draw clear architectural boundaries between the Lakehouse processing tier, **OLTP DBA tuning**, and upstream API/event producers (**Apigee** and **Application Integration**).
3. Author **BigQuery Continuous Queries** consuming `APPENDS()` streams and enriching arriving events inline using a Gemini Enterprise Agent Platform remote model (`gemini-3.8-flash`).
4. Close the loop with **Reverse ETL** (`EXPORT DATA`) delivering prioritized alerts, scores, and profile attributes back to **Pub/Sub**, **Bigtable**, and **Spanner**.
5. Execute a guarded `LIVE-CORE` `us-central1` operational enrichment query with `maximum_bytes_billed >= 50 MiB` (`100 MiB` default) and verify its `10 MiB`/table billing floor.

## 🧠 Intuition First: Calling the Store vs. Trucking the Inventory

Suppose a regional fraud analyst investigates twelve flagged orders and needs each customer's live card-lock flag from PostgreSQL or Spanner. Copying an entire 2 TB operational database every minute just to check twelve rows is like sending a fleet of delivery trucks between stores to ask whether one item is still on the shelf. A quick phone call (**`EXTERNAL_QUERY`**) pushes the `WHERE` filter straight into the operational engine and returns only those twelve rows.

Now flip the scenario: `500` executives refresh a quarterly revenue dashboard every morning against full historical orders. Making `500` live phone calls to the checkout counter stops customers from paying for groceries. In that regime, you either offload the scan onto isolated serverless compute (**Spanner Data Boost**), target a dedicated read replica / AlloyDB columnar engine pool, or replicate history into the Lakehouse once via CDC (`05.2`).

Finally, once the Lakehouse detects a high-value fulfillment delay, leaving that insight parked inside a BI table forces humans to notice it hours later. **BigQuery Continuous Queries** plus **Reverse ETL** act like a live dispatch bell—watching newly appended Bronze rows continuously, calling **`gemini-3.8-flash`** to classify urgency, and publishing an actionable event straight to **Pub/Sub**, **Bigtable**, or **Spanner**.

> **Math Intuition & Go Deeper:** Connect predicate pushdown, network transfer thresholds, and the BigQuery `10 MiB`/table billing floor to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Federation vs. CDC Break-Even

When $Q$ analytical queries per month each pull $b_{\text{pred}}$ GB of post-predicate rows over `EXTERNAL_QUERY`, versus a CDC pipeline replicating $V_{\text{cdc}}$ GB/month of change logs plus storing $V_{\text{table}}$ GB in BigQuery/Iceberg, federation wins on total data moved whenever:

$$Q \cdot b_{\text{pred}} < V_{\text{cdc}}$$

```python
# Compare 400 point lookups (0.002 GB each) vs 5,000 wide BI scans (2.5 GB each) against 80 GB/mo CDC
cdc_gb_month = 80.0
for label, queries, gb_per_query in (("fraud_lookups", 400, 0.002), ("wide_bi_dashboards", 5_000, 2.5)):
    fed_gb = queries * gb_per_query
    choice = "EXTERNAL_QUERY" if fed_gb < cdc_gb_month else "CDC_TO_LAKEHOUSE"
    print(f"{label}: fed={fed_gb:.2f} GB vs cdc={cdc_gb_month:.2f} GB -> {choice}")
```

## Closed-Loop Zero-ETL, Continuous Query & Reverse ETL Architecture

```mermaid
flowchart LR
    subgraph Upstream["Upstream Gateways & OLTP Tier"]
        GW["Apigee / App Integration<br/>(Upstream Producers)"]
        ADB["AlloyDB (Read Pool +<br/>Columnar Engine)"]
        CSQL["Cloud SQL<br/>(Read Replica)"]
        SPN["Cloud Spanner<br/>(Data Boost Isolated Compute)"]
        BT["Cloud Bigtable<br/>(App Profile Batch Routing)"]
    end

    subgraph BQPlane["BigQuery & Lakehouse Plane (us-central1)"]
        BRZ["lakehouse_bronze.orders_raw<br/>(APPENDS Change History)"]
        SLV["lakehouse_silver.customers<br/>(Enriched Context)"]
        CQ["BigQuery Continuous Query<br/>(Streaming SQL + gemini-3.8-flash)"]
    end

    subgraph Reverse["Reverse ETL Operational Targets"]
        PS["Pub/Sub Topic<br/>(Event-Driven Actions)"]
        BTOUT["Bigtable Table<br/>(Sub-10ms Feature Serving)"]
        SPNOUT["Spanner Table<br/>(Transactional State Update)"]
    end

    GW -- "Publish events" --> BRZ
    ADB -. "EXTERNAL_QUERY" .-> CQ
    CSQL -. "EXTERNAL_QUERY" .-> CQ
    SPN -. "EXTERNAL_QUERY (Data Boost)" .-> CQ
    BT -. "External Table" .-> CQ
    BRZ --> CQ
    SLV --> CQ
    CQ -- "EXPORT DATA" --> PS
    CQ -- "EXPORT DATA" --> BTOUT
    CQ -- "EXPORT DATA" --> SPNOUT
```

## Zero-ETL Federation Matrix & Scope Boundaries

| System / Concern | Access Pattern | OLTP Isolation Control | Latency / Freshness | Architectural Role |
| :--- | :--- | :--- | :--- | :--- |
| **AlloyDB for PostgreSQL** | `EXTERNAL_QUERY` (PostgreSQL dialect pushdown) | Dedicated read pool + columnar engine | Real-time (live read) | Federated analytical enrichment over Postgres operational stores |
| **Cloud SQL (MySQL / Postgres)** | `EXTERNAL_QUERY` (source SQL pushdown) | Dedicated read replica (never primary writer) | Real-time (live read) | Point lookups & low-volume transactional reference joins |
| **Cloud Spanner** | `EXTERNAL_QUERY` (GoogleSQL / PG) | **Spanner Data Boost** (serverless isolated compute) | Real-time (zero OLTP impact) | Globally consistent operational tables joined safely with BigQuery |
| **Cloud Bigtable** | BigQuery External Table (`EXTERNAL_DATA_CONFIG`) | Dedicated batch-analytics App Profile (low priority) | Real-time (row-key scans) | Wide-column IoT, time-series, and low-latency feature tables |
| **OLTP DBA Tuning** *(comparison / boundary row)* | B-tree/GIN index fill, autovacuum, InnoDB pools, lock graphs | Owned by operational DBAs outside the Lakehouse | N/A (database internals) | Out of Lakehouse ETL scope; protect via read replicas & Data Boost |
| **Apigee / Application Integration** *(comparison / boundary row)* | API gateway mediation, SaaS connectors, payload shaping | Rate limits, OAuth/mTLS at edge | Sub-second HTTP/event | Upstream event producers publishing into Pub/Sub/Kafka—not analytical engines |

## Reference Federation, Continuous Query & Reverse ETL Patterns

### 1. Federated `EXTERNAL_QUERY` (Spanner Data Boost & AlloyDB Read Pool)

Always embed selective `WHERE` predicates and explicit column lists inside the remote SQL string so filtering happens inside the source engine before rows cross into BigQuery:

```sql
-- Spanner Data Boost federation (enable data_boost_enabled on the Spanner connection)
SELECT
  s.order_id,
  s.fulfillment_state,
  c.tier
FROM EXTERNAL_QUERY(
  '${PROJECT_ID}.us-central1.spanner_databoost_conn',
  '''
  SELECT order_id, customer_id, fulfillment_state
  FROM live_orders
  WHERE updated_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 15 MINUTE)
    AND fulfillment_state = 'DELAYED'
  '''
) AS s
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON s.customer_id = c.customer_id;
```

### 2. BigQuery Continuous Queries + `gemini-3.8-flash` Enrichment

Continuous queries run persistently inside a dedicated **Enterprise or Enterprise Plus slot reservation** (`CONTINUOUS` assignment type) using `APPENDS(TABLE ...)` over append streams. Combine them with a Gemini Enterprise Agent Platform remote model referencing canonical **`gemini-3.8-flash`** to classify priority or draft structured triage notices as orders arrive:

```sql
-- Continuous query exporting enriched high-value alerts to Pub/Sub (run on CONTINUOUS reservation)
EXPORT DATA
OPTIONS (
  format = 'CLOUD_PUBSUB',
  uri = 'https://pubsub.googleapis.com/projects/${PROJECT_ID}/topics/lakehouse-order-alerts'
) AS
SELECT
  TO_JSON_STRING(STRUCT(
    order_id,
    customer_id,
    region,
    total_usd,
    ml_generate_text_llm_result AS triage_summary,
    CURRENT_TIMESTAMP() AS emitted_ts
  )) AS message
FROM ML.GENERATE_TEXT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.gemini_flash_enrich`,
  (
    SELECT
      order_id,
      customer_id,
      region,
      total_usd,
      CONCAT('Classify fulfillment priority (HIGH/NORMAL) in 10 words: region=', region, ', status=', status, ', usd=', CAST(total_usd AS STRING)) AS prompt
    FROM APPENDS(TABLE `${PROJECT_ID}.lakehouse_bronze.orders_raw`, CURRENT_TIMESTAMP() - INTERVAL 10 MINUTE, NULL)
    WHERE total_usd >= 200
  ),
  STRUCT(0.0 AS temperature, 64 AS max_output_tokens, TRUE AS flatten_json_output)
);
```

### 3. Reverse ETL Targets (`Pub/Sub`, `Bigtable`, `Spanner`, `Vertex AI Feature Store`)

| Target | Delivery Mechanism | Best-Fit Operational Use Case |
| :--- | :--- | :--- |
| **Pub/Sub** | `EXPORT DATA OPTIONS (format = 'CLOUD_PUBSUB', uri = ...)` | Real-time customer notifications, fraud webhooks, downstream microservices, Application Integration triggers |
| **Cloud Bigtable** | `EXPORT DATA OPTIONS (format = 'CLOUD_BIGTABLE', uri = ...)` (Continuous or scheduled) | Sub-10 ms online personalization profiles, product rankings, and ML feature lookups keyed by `rowkey` |
| **Cloud Spanner** | `EXPORT DATA` / Reverse ETL Dataflow template / Continuous Query sink | Updating globally consistent operational account tiers, credit limits, or entitlement flags |
| **Vertex AI / Gemini Enterprise Agent Platform (`FeatureOnlineStore` / `FeatureView`)** | Scheduled or continuous sync from BigQuery Gold tables/views into `FeatureView` (Bigtable or Optimized online serving) | Low-latency online ML feature & embedding serving governed from Gold Data Products — see [Lesson 10.1](../../10_lakehouse_mlops_agentops_aiops_and_capstone/10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/README.md) |

> [!NOTE]
> **Cost & Model Guardrails:** Remote models in `demo.sql` pin canonical **`gemini-3.8-flash`** (routed to `global` via `lakehouse_lab.config.resolve_model_location`). All BigQuery reads in `demo.py` and `demo.ipynb` execute in `us-central1` with `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) and never store unredacted real PII.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge `LIVE-CORE` notebook covering federation vs. CDC sizing, `EXTERNAL_QUERY` builders, Continuous Query + `gemini-3.8-flash` contract, Reverse ETL routing, and guarded `us-central1` query execution |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI (`--print-plan`, `--sql-dry-run`, and guarded live BigQuery execution against seeded `us-central1` tables) |
| [`exercise.py`](./exercise.py) | Hands-on TODO exercise: implement `choose_operational_integration()` enforcing read-replica / Data Boost safety |
| [`solution.py`](./solution.py) | Complete worked reference solution + guarded live query execution |
| [`demo.sql`](./demo.sql) | Guarded `us-central1` `APPENDS()` preview, high-value triage enrichment, and Reverse ETL payload shaping SQL (100% live dry-run compatible) |
| [`exercise.sql`](./exercise.sql) · [`solution.sql`](./solution.sql) | Hands-on SQL exercise and solution generating `CLOUD_PUBSUB` / `CLOUD_BIGTABLE`-shaped Reverse ETL payloads |

```bash
# 1. Offline execution plan & SQL guardrail check ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run estimate ($0)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/demo.py --sql-dry-run

# 3. Live-Core guarded execution in us-central1 (maximum_bytes_billed >= 50 MiB)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/demo.py
```

## Official Documentation Links

- [BigQuery continuous queries introduction](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction)
- [BigQuery change history (`APPENDS` and `CHANGES`)](https://docs.cloud.google.com/bigquery/docs/change-history)
- [Change data capture in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/change-data-capture)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Pub/Sub BigQuery subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery)
- [Datastream overview](https://docs.cloud.google.com/datastream/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
