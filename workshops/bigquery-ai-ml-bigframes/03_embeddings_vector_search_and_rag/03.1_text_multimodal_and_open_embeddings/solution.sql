-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 Solution SQL: Asymmetric Embeddings & Distance Metric Equivalence
-- Namespace: `solution_03_1_*` (disjoint from `demo_03_1_*`)

-- 1. Register dedicated solution remote model for asymmetric task_type encoding
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (ENDPOINT = 'text-embedding-005');

-- 2. Embed business news articles with RETRIEVAL_DOCUMENT task type and store clean vectors
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_bbc_embeddings` AS
SELECT
  article_id,
  category,
  title,
  content,
  embedding AS doc_embedding,
  ARRAY_LENGTH(embedding) AS embedding_dim
FROM AI.GENERATE_EMBEDDING(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`,
  (
    SELECT
      article_id,
      category,
      title,
      CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 600)) AS content
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
    WHERE category = 'business'
    LIMIT 25
  ),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality)
)
WHERE status = ''
  AND ARRAY_LENGTH(embedding) = 768;

-- 3. Encode the analyst question with RETRIEVAL_QUERY and compare COSINE, EUCLIDEAN, and MANHATTAN
WITH query_embedding AS (
  SELECT embedding AS q_emb
  FROM AI.GENERATE_EMBEDDING(
    MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`,
    (
      SELECT 'Central bank interest rate outlook, inflation pressure, and corporate earnings growth' AS content
    ),
    STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality)
  )
  WHERE status = ''
)
SELECT
  d.article_id,
  d.title,
  ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'COSINE'), 6) AS cosine_distance,
  ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'EUCLIDEAN'), 6) AS l2_distance,
  ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'MANHATTAN'), 6) AS manhattan_distance,
  RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'COSINE') ASC) AS cosine_rank,
  RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'EUCLIDEAN') ASC) AS l2_rank,
  RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'MANHATTAN') ASC) AS manhattan_rank
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_bbc_embeddings` AS d
CROSS JOIN query_embedding AS q
ORDER BY cosine_distance ASC
LIMIT 10;

-- 4. Unified multimodal comparison with `gemini-embedding-2` on seeded 10-K filings
SELECT
  doc_id,
  ticker,
  section_name,
  ARRAY_LENGTH(AI.EMBED(body_text, endpoint => 'gemini-embedding-2').result) AS gemini_embedding_2_dim
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
ORDER BY doc_id ASC;
