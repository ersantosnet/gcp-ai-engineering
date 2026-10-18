-- ============================================================================
-- Reference Solution (01_text_and_multimodal_embeddings)
-- ============================================================================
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
