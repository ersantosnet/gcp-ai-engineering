-- ============================================================================
-- Sub-Module 03.1: BQML Foundations, ML.DESCRIBE_DATA & TRANSFORM Pipelines
-- ============================================================================

-- 1. Mandatory Pre-Training Exploration using ML.DESCRIBE_DATA and LIMIT 5
SELECT *
FROM ML.DESCRIBE_DATA(
  (
    SELECT retail_price, cost, category, department
    FROM `bq_ai_workshop.v_ecommerce_products`
  )
);

SELECT product_id, product_name, category, department, retail_price, cost
FROM `bq_ai_workshop.v_ecommerce_products`
LIMIT 5;

-- 2. Train a Logistic Regression Classifier with a Leakage-Free TRANSFORM Clause
CREATE OR REPLACE MODEL `bq_ai_workshop.high_margin_product_clf`
TRANSFORM (
  ML.STANDARD_SCALER(retail_price) OVER () AS scaled_retail_price,
  ML.STANDARD_SCALER(cost) OVER () AS scaled_cost,
  ML.QUANTILE_BUCKETIZE(retail_price, 5) OVER () AS price_quintile,
  ML.FEATURE_CROSS(STRUCT(department, category)) AS dept_category_cross,
  is_high_margin
)
OPTIONS (
  model_type = 'LOGISTIC_REGRESSION',
  input_label_cols = ['is_high_margin'],
  auto_class_weights = TRUE
) AS
SELECT
  retail_price,
  cost,
  department,
  category,
  IF((retail_price - cost) / NULLIF(retail_price, 0) >= 0.55, 1, 0) AS is_high_margin
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0 AND cost > 0;

-- 3. Inspect Transformed Feature Representation via ML.TRANSFORM
SELECT *
FROM ML.TRANSFORM(
  MODEL `bq_ai_workshop.high_margin_product_clf`,
  (SELECT retail_price, cost, department, category FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 5)
);
