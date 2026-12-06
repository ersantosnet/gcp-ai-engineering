# Lesson 05.4 — Gold Serving: Materialized Views, Cross-Cloud MV Replicas, BI Engine, Geospatial & JSON Search

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Public Spatial Reference:** `US` (`geo_us_boundaries`)
**Navigation:** [Module 05 Index](../README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Previous: Lesson 05.3](../05.3_operational_db_zero_etl_continuous_queries_and_reverse_etl/README.md) · [Lecture 05](../../lectures/05_multi_engine_processing_streaming_and_serving.md) · [ADR 05](../../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md)

## Overview & Learning Objectives

A clean Silver layer still disappoints executive stakeholders if every dashboard filter waits twelve seconds, re-scans terabytes of raw JSON blobs, or triggers repeated cross-cloud S3 egress charges. This lesson turns your governed **`us-central1`** Lakehouse tables into a sub-second **Gold serving layer** combining **Materialized Views** (with **Smart Tuning** over BigQuery Native and BigLake/Iceberg tables), **Cross-Cloud Materialized View Replicas**, **BI Engine** in-memory caching, S2-indexed **Geospatial (`GEOGRAPHY`)**, semi-structured **`JSON` `SEARCH INDEX`**, and a **Looker LookML / dbt MetricFlow** semantic layer preview bridging straight into Module `09`.

After completing this lesson, you will be able to:

1. Build incrementally refreshed **Materialized Views** over BigQuery Native and **BigLake / Apache Iceberg** tables using `enable_refresh`, `max_staleness`, and transparent **Smart Tuning** query rewrites.
2. Eliminate recurring remote S3/Iceberg egress on hot BI dashboards using **Cross-Cloud Materialized View Replicas** anchored to Formula `#4` (`cross_cloud_egress_breakeven`).
3. Size **BI Engine** in-memory reservations for high-concurrency, sub-second dashboards while avoiding small-table `10 MiB`/table on-demand join surprises (Formula `#5`).
4. Serve spatial containment and proximity analytics with native **`GEOGRAPHY`** (`ST_CONTAINS`, `ST_DISTANCE`, `ST_DWITHIN`, plus standalone `US` `geo_us_boundaries` boundary notes) and lexical token pruning with **`JSON` `SEARCH INDEX`** (`SEARCH()`).
5. Connect physical Gold serving tables cleanly to **Looker LookML** (`model`, `explore`, PDTs, `materialized_view: yes`, `datagroup`) and **dbt MetricFlow** semantic contracts.

## 🧠 Intuition First: Pre-Chopped Mise en Place vs. Cooking From Scratch

Imagine a coffee shop receiving `400` orders per hour for the exact same morning espresso-and-oat-milk special. Grinding raw green beans and roasting a brand-new batch for every single customer creates a line out the door. Instead, baristas pre-roast beans in incremental batches (**Materialized Views**), keep the hottest pitch-ready batch right beside the register (**BI Engine**), keep an alphabetical recipe index card for special syrup lookups (**`JSON` `SEARCH INDEX`**), and read from a single posted menu board so every barista makes the same drink (**LookML / dbt MetricFlow**).

Equally important is **Smart Tuning**: BI analysts continue querying the canonical base table (`orders_raw` or an Iceberg table), and BigQuery's optimizer transparently substitutes the pre-aggregated Materialized View—merging any unrefreshed delta rows since the last background refresh automatically (or serving pure precomputed results instantly within `max_staleness`). You get precomputed speed without rewriting a single dashboard query.

> **Math Intuition & Go Deeper:** Connect columnar caching, inverted-index selectivity, Formula `#4` (egress break-even), and Formula `#5` (`10 MiB`/table join floor) to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Cross-Cloud MV Replica Break-Even (Formula `#4`)

When a borderless S3/Iceberg dataset of size $D$ TB is scanned $S$ TB/month at cache hit rate $h \in [0, 1]$ with egress price $p_e$ per TB (internet or Cross-Cloud Interconnect) versus local Google Cloud storage price $p_s$ per TB-month plus incremental sync, an MV replica / local copy wins once uncached egress exceeds local storage cost:

$$S \cdot (1 - h) \cdot p_e > D \cdot (p_s + 0.10 \cdot p_e)$$

```python
# Compare borderless federated scans vs local MV replica using lakehouse_lab Formula #4
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven

for hit_rate in (0.20, 0.90):
    res = cross_cloud_egress_breakeven(
        dataset_size_tb=10.0, monthly_scan_tb=80.0, cache_hit_rate=hit_rate, use_cci=False
    )
    print(f"hit_rate={hit_rate:.0%} -> {res['recommended_strategy']} (fed=${res['federated_monthly_usd']}, rep=${res['replicated_monthly_usd']})")
```

## Gold Serving & Semantic Layer Topology

```mermaid
flowchart LR
    subgraph Sources["Base Lakehouse & Borderless Tables"]
        NAT["BigQuery Native Tables<br/>(orders_raw · shipments_geo)"]
        ICE["BigLake / Iceberg Tables<br/>(us-central1 GCS Parquet)"]
        REM["Remote S3 / Iceberg<br/>(Cross-Cloud Connection)"]
    end

    subgraph Accel["Gold Serving Accelerators (us-central1)"]
        MV["Materialized Views<br/>(Smart Tuning + max_staleness)"]
        MVR["Cross-Cloud MV Replicas<br/>(Incremental Local Capacitor)"]
        IDX["JSON SEARCH INDEX<br/>& S2 GEOGRAPHY Pruning"]
        BIE["BI Engine Reservation<br/>(In-Memory Vectorized Cache)"]
    end

    subgraph Sem["Semantic & Consumption Preview (Module 09)"]
        LK["Looker LookML<br/>(Models · Explores · PDTs · Datagroups)"]
        MF["dbt MetricFlow<br/>(Versioned Semantic Metrics)"]
        BI["Dashboards · Connected Sheets ·<br/>Conversational Analytics"]
    end

    NAT --> MV
    ICE --> MV
    REM --> MVR
    NAT --> IDX
    MV --> BIE
    MVR --> BIE
    IDX --> BIE
    BIE --> LK --> BI
    BIE --> MF --> BI
```

## Five Gold Serving Accelerators Compared

| Accelerator | Supported Base Data | Primary Win | Key Tuning Knobs & Caveats |
| :--- | :--- | :--- | :--- |
| **Materialized Views (Smart Tuning)** | BigQuery Native & BigLake / Apache Iceberg tables | Incremental pre-aggregation; transparent SQL rewrite without changing client queries | `enable_refresh = true`, `refresh_interval_minutes`, `max_staleness = INTERVAL ...`; BigLake MVs require supported aggregation shapes & `max_staleness` |
| **Cross-Cloud Materialized View Replicas** | Remote S3 / Iceberg tables via BigQuery Cross-Cloud Connections | Absorbs repeated BI queries locally in Capacitor instead of paying per-query cross-cloud egress | Size against Formula `#4` (`cross_cloud_egress_breakeven`); pair with Cross-Cloud Interconnect (CCI) when refresh bandwidth is large |
| **BI Engine** | BigQuery Native tables, MVs, and views in the same region | Sub-second vectorized in-memory SQL acceleration for high-concurrency BI | Create regional reservation (`us-central1`); use preferred tables for critical Gold dashboards; inspect `bi_engine_statistics` in `INFORMATION_SCHEMA.JOBS` |
| **Geospatial (`GEOGRAPHY`)** | WGS84 spherical points, linestrings, and polygons | Native S2 spatial indexing for `ST_CONTAINS`, `ST_DISTANCE`, `ST_DWITHIN`, `ST_INTERSECTS` | Cluster tables on the `GEOGRAPHY` column for bounding-box pruning; keep `US` public `geo_us_boundaries` isolated from `us-central1` joins |
| **`JSON` `SEARCH INDEX`** | Semi-structured `JSON` (and `STRING`) columns | Inverted token index eliminates full-table string scans on needle-in-a-haystack `SEARCH()` predicates | `CREATE SEARCH INDEX ... ON tbl(payload_json)`; ideal for promo codes, trace IDs, error tokens, and sparse webhook attributes |

## Cross-Cloud Materialized View Replica & BigLake MV Pattern

When a remote Amazon S3 Apache Iceberg table is attached via a **BigQuery Cross-Cloud Connection** (covered end-to-end in Module `07`), a **Materialized View Replica** materializes aggregated or filtered rows into local Capacitor storage inside Google Cloud so executive dashboards never wait on or pay for repeated cross-cloud object reads:

```sql
-- Reference pattern: Cross-Cloud Materialized View over a borderless BigLake Iceberg table
-- (Requires a configured BigQuery Cross-Cloud Connection; covered live-design in Module 07)
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.mv_s3_orders_daily_replica`
OPTIONS (
  enable_refresh = true,
  refresh_interval_minutes = 60,
  max_staleness = INTERVAL 2 HOUR
) AS
SELECT
  region,
  order_date,
  COUNT(*) AS order_count,
  SUM(total_usd) AS gross_revenue_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.s3_iceberg_orders_ext`
GROUP BY region, order_date;
```

## Geospatial & `geo_us_boundaries` Dual-Location Note

In `demo.sql`, we evaluate `ST_CONTAINS(service_zone, origin_point)` and `ST_DISTANCE(origin_point, ST_GEOGPOINT(-93.6091, 41.5868))` directly over our seeded **`us-central1`** table `lakehouse_silver.shipments_geo`. For US census/state/county boundary reference shapes, the read-only **`US`** Borderless Lakehouse public catalog (`gs://lakehouse-public-data`) includes the **`geo_us_boundaries`** namespace. Keep `geo_us_boundaries` exploration queries scoped to `location="US"`, or extract only approved boundary polygons into a `us-central1` dimension table before joining with `shipments_geo`.

## Semantic Layer Preview: Looker LookML & dbt MetricFlow (Setting Up Module `09`)

Physical Gold views and Materialized Views guarantee *fast* queries; a semantic layer guarantees *consistent* business definitions across dashboards, spreadsheets, and AI agents:

- **Looker LookML:** Separates join topology (**models** and **Explores**) from reusable field definitions (**views**, `dimension`, `dimension_group`, `measure`, `synonyms`). For precomputation, LookML supports **Persistent Derived Tables (PDTs)**—including incremental PDTs, aggregate tables for aggregate awareness, and database-managed **`materialized_view: yes`**—coordinated with BigQuery ETL schedules via **`datagroup`** (`sql_trigger`, `interval_trigger`, `max_cache_age`). Note two BigQuery operational rules: PDTs require a scratch dataset (`Temp Project` / `Temp Database`), and OAuth BigQuery connections require a dedicated service account configured in **PDT Overrides**. Governed Explores publish seamlessly to **Connected Sheets for Looker** and **Looker Studio Pro** (note: the Looker connector cannot reach instances inside a VPC Service Controls perimeter) and ground **Looker Conversational Analytics** in Module `09`.
- **dbt MetricFlow:** Declares version-controlled semantic models, entities, dimensions, and derived metrics in YAML alongside SQL transformations—and syncs into Knowledge Catalog via Managed Connectivity (`manifest.json` + semantic metadata).

```lookml
# Illustrative LookML view preview over our us-central1 Gold serving view (expanded in Module 09)
view: gold_regional_revenue {
  sql_table_name: `PROJECT_ID.lakehouse_gold.mv_regional_orders_serving` ;;

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
    description: "Google Cloud fulfillment region (for example, us-central1)."
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  measure: total_orders {
    type: sum
    sql: ${TABLE}.order_count ;;
  }

  measure: gross_revenue_usd {
    type: sum
    value_format_name: usd
    sql: ${TABLE}.gross_revenue_usd ;;
    description: "Total gross order value in USD across completed and shipped orders."
  }
}
```

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge `LIVE-CORE` notebook running Materialized View DDL/queries, Formula `#4` cross-cloud replica break-even, Formula `#5` join floor, `GEOGRAPHY` containment/distance, `JSON` `SEARCH()`, and LookML/MetricFlow contract validation |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI (`--print-plan`, `--sql-dry-run`, and guarded live execution in `us-central1`) |
| [`exercise.py`](./exercise.py) | Hands-on TODO exercise: implement `recommend_gold_serving_stack()` pairing MVs, MV Replicas, BI Engine, `GEOGRAPHY`, and `SEARCH INDEX` |
| [`solution.py`](./solution.py) | Complete reference solution + guarded live serving execution |
| [`demo.sql`](./demo.sql) | `us-central1` Materialized View (`enable_refresh`, `max_staleness`), `GEOGRAPHY` `ST_CONTAINS`/`ST_DISTANCE`, `JSON` `SEARCH INDEX` + `SEARCH()`, and LookML-ready Gold serving query |
| [`exercise.sql`](./exercise.sql) · [`solution.sql`](./solution.sql) | Starter exercise and worked SQL combining `SEARCH(payload_json, ...)` with regional revenue aggregation and geospatial distance |

```bash
# 1. Offline plan & static SQL guardrail check ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run estimate ($0)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/demo.py --sql-dry-run

# 3. Live-Core guarded serving queries in us-central1 (maximum_bytes_billed >= 50 MiB)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/05_multi_engine_processing_streaming_and_serving/05.4_gold_serving_mv_replicas_bi_engine_geo_and_json_search/demo.py
```

## Official Documentation Links

- [BigQuery materialized views & Smart Tuning](https://docs.cloud.google.com/bigquery/docs/materialized-views)
- [BigQuery BI Engine overview](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro)
- [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api)
- [Looker documentation introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Lakehouse public datasets (`geo_us_boundaries`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
