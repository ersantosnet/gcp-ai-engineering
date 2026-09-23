-- ============================================================================
-- Hands-On Exercise & Reference Solution: 07.3 — In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits
-- Dataset: `bq_ai_workshop` (Connects to Modules 01–06)
-- ============================================================================

-- [EXERCISE PROMPT]:
-- Using the `bq_ai_workshop` schema from Modules 01–06, implement and verify the
-- production MLOps query pattern for 07.3.

-- [REFERENCE SOLUTION]:
-- ============================================================================
-- Lesson 07.3: In-Warehouse Data Skew (ML.VALIDATE_DATA_SKEW), Drift
--              (ML.VALIDATE_DATA_DRIFT), TFDV Profiles & Vector/GenAI Health
-- Connects to: Mod 01 (`support_tickets`), Mod 02 (`VECTOR_INDEXES`), Mod 03 (`v_ecommerce_products`)
-- ============================================================================

-- 1. Simulate a skewed production serving batch of e-commerce products (e.g. luxury price spike)
CREATE OR REPLACE VIEW `bq_ai_workshop.v_ecommerce_serving_batch_skewed` AS
SELECT
  product_id,
  retail_price * 2.85 AS retail_price,  -- Intentional distribution shift!
  cost * 2.10 AS cost,
  category,
  department
FROM `bq_ai_workshop.v_ecommerce_products`
LIMIT 500;

-- 2. Detect Training-Serving Skew against cached statistics inside `high_margin_product_clf_v1`
SELECT
  input,
  metric,
  threshold,
  value,
  is_anomaly
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `bq_ai_workshop.high_margin_product_clf_v1`,
  TABLE `bq_ai_workshop.v_ecommerce_serving_batch_skewed`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
)
WHERE is_anomaly = TRUE;

-- 3. Compare two arbitrary tables/windows directly using ML.VALIDATE_DATA_DRIFT
SELECT
  input,
  metric,
  threshold,
  value,
  is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  TABLE `bq_ai_workshop.v_ecommerce_products`,
  TABLE `bq_ai_workshop.v_ecommerce_serving_batch_skewed`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
);

-- 4. Audit Module 02 Vector Index Coverage & Refresh Health via INFORMATION_SCHEMA
SELECT
  table_name,
  index_name,
  index_status,
  coverage_percentage,
  last_refresh_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEXES`;
