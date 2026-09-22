-- ============================================================================
-- Sub-Module 02.1: Text, Image & Multimodal Embeddings (AI.EMBED & AI.GENERATE_EMBEDDING)
-- ============================================================================

-- 1. Register a Remote Embedding Model over Vertex AI `text-embedding-005`
CREATE OR REPLACE MODEL `bq_ai_workshop.text_embedding_model`
REMOTE WITH CONNECTION DEFAULT
OPTIONS (
  endpoint = 'text-embedding-005'
);

-- 2. Scalar AI.EMBED: Compute embedding vector directly in SELECT
SELECT
  ticket_id,
  product_area,
  AI.EMBED(
    ticket_text,
    connection_id => 'DEFAULT',
    endpoint => 'text-embedding-005'
  ).result AS embedding_vector
FROM `bq_ai_workshop.support_tickets`
LIMIT 5;

-- 3. Table-Valued AI.GENERATE_EMBEDDING (Must be placed in FROM clause with `content` column)
CREATE OR REPLACE TABLE `bq_ai_workshop.bbc_article_embeddings` AS
SELECT
  article_id,
  category,
  title,
  content AS article_excerpt,
  embedding
FROM AI.GENERATE_EMBEDDING(
  MODEL `bq_ai_workshop.text_embedding_model`,
  (
    SELECT
      article_id,
      category,
      title,
      article_excerpt AS content
    FROM `bq_ai_workshop.v_bbc_articles`
    LIMIT 250
  ),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality)
);
