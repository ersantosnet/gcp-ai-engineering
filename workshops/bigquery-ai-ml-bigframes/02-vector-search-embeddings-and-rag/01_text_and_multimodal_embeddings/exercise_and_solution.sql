-- ============================================================================
-- Exercise 02.1: Generating Product Catalog Embeddings with AI.GENERATE_EMBEDDING
-- ============================================================================
-- TASK:
-- Use `AI.GENERATE_EMBEDDING` (in the `FROM` clause) with `MODEL bq_ai_workshop.text_embedding_model`
-- to embed 100 products from `bq_ai_workshop.v_ecommerce_products` (aliasing `rich_description AS content`)
-- and verify `ARRAY_LENGTH(embedding) = 768`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
SELECT
  product_id,
  product_name,
  category,
  ARRAY_LENGTH(embedding) AS vector_dims,
  embedding
FROM AI.GENERATE_EMBEDDING(
  MODEL `bq_ai_workshop.text_embedding_model`,
  (
    SELECT
      product_id,
      product_name,
      category,
      rich_description AS content
    FROM `bq_ai_workshop.v_ecommerce_products`
    LIMIT 100
  ),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type)
);
