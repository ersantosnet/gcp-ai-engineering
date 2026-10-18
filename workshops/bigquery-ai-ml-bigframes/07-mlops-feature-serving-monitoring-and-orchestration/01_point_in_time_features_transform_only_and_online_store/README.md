# 07.1 — Point-in-Time Feature Engineering (`ML.FEATURES_AT_TIME`), `TRANSFORM_ONLY` Models & Agent Platform `FeatureOnlineStore`

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames | **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Connects directly to **Module 01 (`bq_ai_workshop.support_tickets`)**, **Module 03 (`bq_ai_workshop.v_ecommerce_products`)**, and **Module 05 (`bigframes.ml`)** by replacing static feature tables with leakage-free temporal lookups (`ML.FEATURES_AT_TIME`), reusable `MODEL_TYPE = 'TRANSFORM_ONLY'` feature pipelines (`ML.TRANSFORM`), and sub-2ms online serving via **Agent Platform `FeatureOnlineStore`**.

## 🎯 Learning Objectives

By completing **07.1 — Point-in-Time Feature Engineering (`ML.FEATURES_AT_TIME`), `TRANSFORM_ONLY` Models & Agent Platform `FeatureOnlineStore`**, you will be able to:
1. **Connect Warehouse AI/ML to Production MLOps:** Operationalize the `bq_ai_workshop` tables and models from Modules 01–06 without data duplication.
2. **Compare All Competing Options ("More Than One Way To Do It"):** Use the structured trade-off matrix below to choose between in-warehouse SQL functions and managed **Gemini Enterprise Agent Platform** services based on latency SLAs, scale, and TCO.
3. **Execute & Verify End-to-End Code:** Run the annotated GoogleSQL (`demo.sql`), Python/BigFrames runner (`demo.py`), interactive notebook (`demo.ipynb`), and hands-on exercise (`exercise.sql` & `solution.sql`).

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect the quantitative multi-option trade-off table locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API** and **Vertex AI / Agent Platform API** enabled (`bq_ai_workshop` schema).

---

## 1. Architecture & Seamless Connection to Modules 01–06

```mermaid
flowchart LR
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT1["Option 1: - `ML.FEATURES_AT_TIME` (Point-in-Time SQL TVF)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT2["Option 2: - `MODEL_TYPE = 'TRANSFORM_ONLY'` + `ML.TRANSFORM`"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT3["Option 3: - Agent Platform `FeatureOnlineStore` (Optimized Serving)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT4["Option 4: - Agent Platform `FeatureOnlineStore` (Bigtable Serving)"]
```

---

## 2. Multi-Option Trade-Off & Decision Matrix ("More Than One Way To Do It")

| Option / Pattern | SQL / SDK Syntax & Resource | Latency & Scale Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`ML.FEATURES_AT_TIME` (Point-in-Time SQL TVF)** | `ML.FEATURES_AT_TIME(TABLE features, time => ..., num_rows => 1)` | Batch SQL (~1–5s for millions of entities) | BigQuery SQL bytes scanned ($0 storage duplication) | Prevents time-travel data leakage during training set construction by joining each ticket/order (`support_tickets`) strictly with feature values known at `cutoff_time` | Offline/batch SQL function—not designed for `<5ms` synchronous microservice lookups | Constructing leakage-free historical training datasets in BigQuery ML & BigFrames |
| **`MODEL_TYPE = 'TRANSFORM_ONLY'` + `ML.TRANSFORM`** | `CREATE MODEL ... TRANSFORM(...) OPTIONS(model_type='TRANSFORM_ONLY')` | In-warehouse slot execution | $0 extra storage (persists scaling/vocab stats in model metadata) | Decouples feature engineering (`ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`, `AI.EMBED`) from a specific classifier so multiple BQML, BigFrames, and PyTorch models share identical feature semantics | Scoped to SQL `TRANSFORM` functions | Reusable warehouse-scale feature preprocessing shared across multiple downstream models |
| **Agent Platform `FeatureOnlineStore` (**Optimized Serving**)** | `FeatureGroup` (Zero-Copy BQ) + `FeatureView` + `Optimized` Online Store | **< 2.0 ms p99** online REST/gRPC lookup | Online store node hours ($0 duplicate offline storage) | Zero data duplication from `bq_ai_workshop` tables, `<2ms` tail latency, and supports **built-in Vector/Embedding KNN lookups** alongside scalar features | Requires scheduled/continuous `FeatureView` sync from BigQuery | Real-time production microservices & AI agents needing `<2ms` customer/product features |
| **Agent Platform `FeatureOnlineStore` (**Bigtable Serving**)** | `FeatureGroup` + `FeatureView` + `Bigtable` Online Store | **5.0 – 10.0 ms p99** online lookup | Bigtable node hours ($0.65/node/hr) | Massive streaming write throughput (100k+ writes/sec) and instant row mutations | Slightly higher p99 read tail latency than Optimized Serving; no native vector KNN search | High-velocity streaming telemetry tables with continuous row updates |

---

## 3. Production GoogleSQL & Agent Platform Blueprint

```sql
-- ============================================================================
-- Lesson 07.1: Point-in-Time Feature Engineering (ML.FEATURES_AT_TIME),
--              TRANSFORM_ONLY Models & Agent Platform FeatureOnlineStore Sync
-- Connects to: `bq_ai_workshop.support_tickets` (Mod 01) & `v_ecommerce_products` (Mod 03)
-- ============================================================================

-- 1. Create a temporal customer & product feature history table in `bq_ai_workshop`
CREATE OR REPLACE TABLE `bq_ai_workshop.customer_product_feature_history` AS
SELECT
  ticket_id AS entity_id,
  TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY) AS feature_timestamp,
  arr_usd,
  CASE customer_tier WHEN 'Enterprise' THEN 3 WHEN 'Mid-Market' THEN 2 ELSE 1 END AS tier_priority_score,
  LENGTH(ticket_text) AS ticket_char_length
FROM `bq_ai_workshop.support_tickets`
UNION ALL
SELECT
  ticket_id AS entity_id,
  CURRENT_TIMESTAMP() AS feature_timestamp,
  arr_usd * 1.12 AS arr_usd,
  CASE customer_tier WHEN 'Enterprise' THEN 3 WHEN 'Mid-Market' THEN 2 ELSE 1 END AS tier_priority_score,
  LENGTH(ticket_text) + 25 AS ticket_char_length
FROM `bq_ai_workshop.support_tickets`;

-- 2. Retrieve leakage-free Point-in-Time features using ML.FEATURES_AT_TIME
SELECT *
FROM ML.FEATURES_AT_TIME(
  TABLE `bq_ai_workshop.customer_product_feature_history`,
  time => TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 3 DAY),
  num_rows => 1,
  ignore_feature_nulls => TRUE
);

-- 3. Create a reusable TRANSFORM_ONLY Feature Engineering Model over `v_ecommerce_products` (Module 03)
CREATE OR REPLACE MODEL `bq_ai_workshop.ecommerce_feature_transformer`
TRANSFORM (
  product_id,
  ML.STANDARD_SCALER(retail_price) OVER () AS scaled_retail_price,
  ML.STANDARD_SCALER(cost) OVER () AS scaled_cost,
  ML.QUANTILE_BUCKETIZE(retail_price - cost, 4) OVER () AS margin_quartile_bucket,
  category,
  department
)
OPTIONS (
  model_type = 'TRANSFORM_ONLY'
) AS
SELECT product_id, retail_price, cost, category, department
FROM `bq_ai_workshop.v_ecommerce_products`;

-- 4. Apply the reusable feature pipeline via ML.TRANSFORM for downstream BQML, BigFrames, or FeatureOnlineStore
SELECT *
FROM ML.TRANSFORM(
  MODEL `bq_ai_workshop.ecommerce_feature_transformer`,
  TABLE `bq_ai_workshop.v_ecommerce_products`
)
LIMIT 15;
```

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.ipynb`](./demo.ipynb)** — Interactive BigQuery Studio / Colab Enterprise Notebook (`%%bigquery` + `bigframes` + Trade-Off Chart + `df_exercise` & `df_solution`).
2. **[`demo.sql`](./demo.sql)** — Annotated GoogleSQL script operating directly on `bq_ai_workshop`.
3. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
4. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** & **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py)** — Hands-on MLOps challenge and verified reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Official URL |
| :--- | :--- |
| [Point-in-Time Feature Lookup with ML.FEATURES_AT_TIME](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-features-at-time) | `bigqueryml-syntax-features-at-time` |
| [Preprocess Features with the TRANSFORM Clause](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-transform) | `bigqueryml-syntax-create-transform` |
| [Apply Feature Transformations with ML.TRANSFORM](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transform) | `bigqueryml-syntax-transform` |
| [Feature Preprocessing Overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/preprocess-overview) | `preprocess-overview` |
| [Agent Platform FeatureOnlineStore REST Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores) | `projects.locations.featureOnlineStores` |
