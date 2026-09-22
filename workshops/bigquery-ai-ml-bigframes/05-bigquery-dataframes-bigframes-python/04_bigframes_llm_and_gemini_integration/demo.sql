-- ============================================================================
-- Sub-Module 05.4: Hybrid Predictive ML + Gemini Enrichment Pipeline in SQL
-- ============================================================================

-- Equivalent pushdown query executed when chaining a BQML classifier with Gemini:
WITH scored_products AS (
  SELECT
    product_id,
    product_name,
    category,
    retail_price,
    predicted_is_high_margin
  FROM ML.PREDICT(
    MODEL `bq_ai_workshop.high_margin_product_clf`,
    (SELECT product_id, product_name, category, department, retail_price, cost FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 10)
  )
)
SELECT
  product_id,
  product_name,
  predicted_is_high_margin,
  AI.GENERATE(
    CONCAT('Write a 1-sentence ad copy for high-margin product: ', product_name, ' in ', category),
    connection_id => 'DEFAULT',
    endpoint => 'gemini-2.5-flash'
  ).result AS ad_copy
FROM scored_products
WHERE predicted_is_high_margin = 1;
