-- ============================================================================
-- Sub-Module 02.2: Autonomous Embedding Generation & AI.SIMILARITY
-- ============================================================================

-- 1. Create a Table with an Asynchronous Autonomous Embedding Column
CREATE OR REPLACE TABLE `bq_ai_workshop.kb_articles_autonomous` (
  doc_id STRING,
  category STRING,
  title STRING,
  body STRING,
  body_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
    GENERATED ALWAYS AS (
      AI.EMBED(body, endpoint => 'text-embedding-005')
    ) STORED OPTIONS (asynchronous = TRUE)
);

-- 2. Insert raw text rows — BigQuery automatically computes `body_embedding` in the background!
INSERT INTO `bq_ai_workshop.kb_articles_autonomous` (doc_id, category, title, body)
VALUES
  ('KB-01', 'Vector Indexes', 'Choosing IVF vs TREE_AH', 'Use TREE_AH (ScaNN) for high-recall low-latency vector search with asymmetric hashing.'),
  ('KB-02', 'Time Series', 'TimesFM 2.5 vs ARIMA_PLUS', 'AI.FORECAST uses TimesFM for zero-shot forecasting without model training.'),
  ('KB-03', 'BigFrames', 'Partial Ordering Mode', 'Enable ordering_mode=partial in BigFrames to eliminate global window sort bottlenecks.');

-- 3. Inspect background embedding generation status
SELECT
  doc_id,
  title,
  body_embedding.status AS embed_status,
  ARRAY_LENGTH(body_embedding.result) AS vector_dim
FROM `bq_ai_workshop.kb_articles_autonomous`;

-- 4. Compute on-the-fly semantic similarity with AI.SIMILARITY
SELECT
  ticket_id,
  product_area,
  ROUND(
    AI.SIMILARITY(
      ticket_text,
      'How do I build a ScaNN vector index and optimize embedding search latency?',
      endpoint => 'text-embedding-005'
    ),
    4
  ) AS cosine_similarity_to_query
FROM `bq_ai_workshop.support_tickets`
ORDER BY cosine_similarity_to_query DESC;

-- 5. Next-Generation Embeddings: Multimodal `gemini-embedding-2` & Open-Weights `embeddinggemma-300m`
SELECT
  ticket_id,
  ARRAY_LENGTH(AI.EMBED(ticket_text, endpoint => 'gemini-embedding-2').result) AS gemini_embedding_2_dim,
  ARRAY_LENGTH(AI.EMBED(ticket_text, endpoint => 'embeddinggemma-300m').result) AS embeddinggemma_dim
FROM `bq_ai_workshop.support_tickets`
LIMIT 3;
