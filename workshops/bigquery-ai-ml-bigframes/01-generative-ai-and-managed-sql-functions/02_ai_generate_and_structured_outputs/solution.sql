-- ============================================================================
-- Reference Solution (02_ai_generate_and_structured_outputs)
-- ============================================================================
-- ============================================================================
SELECT
  product_id,
  product_name,
  target_demographic,
  season,
  seo_keywords
FROM AI.GENERATE_TABLE(
  MODEL `bq_ai_workshop.gemini_flash_remote`,
  (
    SELECT
      product_id,
      product_name,
      CONCAT('Generate marketing metadata for product: ', rich_description) AS prompt
    FROM `bq_ai_workshop.v_ecommerce_products`
    LIMIT 10
  ),
  STRUCT(
    'target_demographic STRING, season STRING, seo_keywords ARRAY<STRING>' AS output_schema,
    0.2 AS temperature
  )
);
