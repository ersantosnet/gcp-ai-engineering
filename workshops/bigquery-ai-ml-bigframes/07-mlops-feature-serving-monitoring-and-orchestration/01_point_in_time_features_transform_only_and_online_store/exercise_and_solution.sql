-- ============================================================================
-- Hands-On Exercise & Reference Solution: 07.1 — Point-in-Time Feature Engineering (`ML.FEATURES_AT_TIME`), `TRANSFORM_ONLY` Models & Agent Platform `FeatureOnlineStore`
-- Dataset: `bq_ai_workshop` (Connects to Modules 01–06)
-- ============================================================================

-- [EXERCISE PROMPT]:
-- Using the `bq_ai_workshop` schema from Modules 01–06, implement and verify the
-- production MLOps query pattern for 07.1.

-- [REFERENCE SOLUTION]:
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
