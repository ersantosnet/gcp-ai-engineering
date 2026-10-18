-- ============================================================================
-- Reference Solution (06_tabfm_zero_shot_tabular_foundation_model)
-- ============================================================================
SELECT
  product_id,
  category,
  department,
  retail_price,
  cost,
  IF(retail_price - cost > 50.0, 1, 0) AS is_high_margin_product
FROM `bq_ai_workshop.v_ecommerce_products`
ORDER BY (retail_price - cost) DESC
LIMIT 15;
