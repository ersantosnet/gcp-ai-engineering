-- ============================================================================
-- Sub-Module 03.3: Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis
-- ============================================================================

-- 1. Local Shapley Attributions per Prediction with ML.EXPLAIN_PREDICT
SELECT
  product_id,
  product_name,
  predicted_is_high_margin,
  probability,
  top_feature_attributions
FROM ML.EXPLAIN_PREDICT(
  MODEL `bq_ai_workshop.high_margin_product_clf`,
  (
    SELECT product_id, product_name, retail_price, cost, department, category
    FROM `bq_ai_workshop.v_ecommerce_products`
    LIMIT 10
  ),
  STRUCT(3 AS top_k_features)
);

-- 2. Contribution Analysis Model: Identify Key Segment Drivers Between Control (0) and Test (1)
CREATE OR REPLACE MODEL `bq_ai_workshop.revenue_contribution_model`
OPTIONS (
  model_type = 'CONTRIBUTION_ANALYSIS',
  contribution_metric = 'SUM(retail_price)',
  dimension_id_cols = ['department', 'category'],
  is_test_col = 'is_current_period',
  min_apriori_support = 0.02
) AS
SELECT
  department,
  category,
  retail_price,
  IF(MOD(product_id, 2) = 0, TRUE, FALSE) AS is_current_period
FROM `bq_ai_workshop.v_ecommerce_products`;

-- 3. Retrieve Ranked Segment Insights via ML.GET_INSIGHTS
SELECT
  contributors,
  metric_test,
  metric_control,
  difference,
  relative_difference,
  unexpected_difference
FROM ML.GET_INSIGHTS(MODEL `bq_ai_workshop.revenue_contribution_model`)
ORDER BY ABS(unexpected_difference) DESC
LIMIT 10;
