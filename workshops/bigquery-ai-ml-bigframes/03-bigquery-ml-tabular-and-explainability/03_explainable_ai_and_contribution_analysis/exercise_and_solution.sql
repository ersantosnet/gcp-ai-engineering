-- ============================================================================
-- Exercise 03.3: Ratio-Metric Contribution Analysis (Gross Margin Ratio)
-- ============================================================================
-- TASK:
-- Create a `CONTRIBUTION_ANALYSIS` model named `bq_ai_workshop.margin_ratio_contribution`
-- using a ratio metric `SUM(retail_price - cost) / SUM(retail_price)` across `['department', 'brand']`
-- and query the top 5 unexpected ratio shifts using `ML.GET_INSIGHTS`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
CREATE OR REPLACE MODEL `bq_ai_workshop.margin_ratio_contribution`
OPTIONS (
  model_type = 'CONTRIBUTION_ANALYSIS',
  contribution_metric = 'SUM(gross_profit) / SUM(retail_price)',
  dimension_id_cols = ['department', 'brand'],
  is_test_col = 'is_test_slice',
  min_apriori_support = 0.01
) AS
SELECT
  department,
  IFNULL(brand, 'Unbranded') AS brand,
  retail_price - cost AS gross_profit,
  retail_price,
  IF(MOD(product_id, 2) = 1, TRUE, FALSE) AS is_test_slice
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0;

SELECT
  contributors,
  metric_test,
  metric_control,
  unexpected_difference
FROM ML.GET_INSIGHTS(MODEL `bq_ai_workshop.margin_ratio_contribution`)
ORDER BY ABS(unexpected_difference) DESC
LIMIT 5;
