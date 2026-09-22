-- ============================================================================
-- Sub-Module 05.1: Equivalent SQL Compiled by BigFrames Partial Ordering Session
-- ============================================================================

-- When `bpd.options.bigquery.ordering_mode = 'partial'` is active, BigFrames
-- compiles DataFrame filtering & groupby aggregations into pure pushdown SQL
-- WITHOUT `ROW_NUMBER() OVER ()` global sorting overhead:

SELECT
  department,
  category,
  COUNT(*) AS product_count,
  ROUND(AVG(retail_price), 2) AS avg_retail_price,
  ROUND(AVG(retail_price - cost), 2) AS avg_gross_margin
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 25.0
GROUP BY department, category
ORDER BY avg_gross_margin DESC
LIMIT 15;
