-- ============================================================================
-- Hands-On Exercise & Reference Solution: 07.2 — Unified Model Registry (`MODEL_REGISTRY='VERTEX_AI'`), Version Aliases (`champion`/`challenger`), `EXPORT MODEL` & Hybrid Serving
-- Dataset: `bq_ai_workshop` (Connects to Modules 01–06)
-- ============================================================================

-- [EXERCISE PROMPT]:
-- Using the `bq_ai_workshop` schema from Modules 01–06, implement and verify the
-- production MLOps query pattern for 07.2.

-- [REFERENCE SOLUTION]:
-- ============================================================================
-- Lesson 07.2: Unified Model Registry (MODEL_REGISTRY='VERTEX_AI'), Version Aliases,
--              EXPORT MODEL & Hybrid Batch/Online Serving
-- Connects to: `bq_ai_workshop.v_ecommerce_products` (Mod 03 & Mod 05)
-- ============================================================================

-- 1. Train & Register a BQML Model directly into Agent Platform Model Registry
--    with semantic Version Aliases ('champion', 'production')
CREATE OR REPLACE MODEL `bq_ai_workshop.high_margin_product_clf_v1`
TRANSFORM (
  ML.STANDARD_SCALER(retail_price) OVER () AS scaled_price,
  ML.STANDARD_SCALER(cost) OVER () AS scaled_cost,
  category,
  department,
  IF(retail_price - cost > 25.0, 1, 0) AS is_high_margin
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['is_high_margin'],
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq_ecommerce_high_margin_classifier',
  vertex_ai_model_version_aliases = ['champion', 'production-v1']
) AS
SELECT retail_price, cost, category, department
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price IS NOT NULL AND cost IS NOT NULL;

-- 2. Register an existing BQML model post-creation (or update aliases to 'challenger') via ALTER MODEL
ALTER MODEL `bq_ai_workshop.high_margin_product_clf_v1`
SET OPTIONS (
  vertex_ai_model_version_aliases = ['champion', 'verified-prod']
);

-- 3. Export the BQML Model (including its automatic `/transform` preprocessing graph!) to Cloud Storage
-- EXPORT MODEL `bq_ai_workshop.high_margin_product_clf_v1`
-- OPTIONS (URI = 'gs://enterprise-mlops-staging/exported_bqml_models/high_margin_v1/');

-- 4. Run In-Warehouse Batch Inference via ML.PREDICT (Zero-Copy Batch Mode)
SELECT
  product_id,
  product_name,
  category,
  retail_price,
  predicted_is_high_margin,
  predicted_is_high_margin_probs[OFFSET(0)].prob AS high_margin_confidence
FROM ML.PREDICT(
  MODEL `bq_ai_workshop.high_margin_product_clf_v1`,
  (SELECT * FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 25)
);
