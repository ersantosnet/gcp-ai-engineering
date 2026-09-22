-- ============================================================================
-- Exercise 01.2: Structured E-Commerce Product Enrichment with AI.GENERATE_TABLE
-- ============================================================================
-- TASK:
-- Use `AI.GENERATE_TABLE` with `MODEL bq_ai_workshop.gemini_flash_remote` on 10 products
-- from `bq_ai_workshop.v_ecommerce_products` (remember to alias the prompt column as `prompt`!)
-- and extract an `output_schema` of:
-- `'target_demographic STRING, season STRING, seo_keywords ARRAY<STRING>'`

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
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
