-- ============================================================================
-- Sub-Module 02.4: VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)
-- ============================================================================

-- 1. Single-Query Semantic Retrieval with VECTOR_SEARCH
SELECT
  base.article_id,
  base.category,
  base.title,
  ROUND(distance, 4) AS cosine_distance,
  base.article_excerpt
FROM VECTOR_SEARCH(
  TABLE `bq_ai_workshop.bbc_article_embeddings`,
  'embedding',
  (
    SELECT
      AI.EMBED(
        'central bank interest rate decisions and inflation outlook',
        connection_id => 'DEFAULT',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
  ),
  top_k => 5,
  distance_type => 'COSINE',
  options => '{"use_brute_force": true}'
)
ORDER BY cosine_distance ASC;

-- 2. Simplified Semantic & Hybrid Search with AI.SEARCH on Autonomous Embedding Tables
SELECT
  base.doc_id,
  base.category,
  base.title,
  base.body,
  score
FROM AI.SEARCH(
  TABLE `bq_ai_workshop.kb_articles_autonomous`,
  'body',
  'ScaNN TREE_AH vector index latency',
  top_k => 3
);
