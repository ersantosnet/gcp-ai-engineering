-- ============================================================================
-- Reference Solution (01_bigframes_architecture_sessions_and_ordering)
-- ============================================================================
SELECT
  department,
  ROUND(AVG(retail_price), 2) AS mean_retail_price,
  ROUND(AVG(cost), 2) AS mean_cost
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 20.0
GROUP BY department;
