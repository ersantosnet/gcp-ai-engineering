-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 Solution SQL: Two-Stage Hybrid Retrieval & Positional GA AI.RANK
-- Namespace: `solution_03_4_*` (disjoint from `demo_03_4_*`)

-- 1. Build dedicated solution research corpus with embeddings
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus` AS
WITH bbc_slice AS (
  SELECT
    article_id AS doc_id,
    'MARKET' AS ticker,
    category AS section_name,
    CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS body_text
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
  WHERE category = 'business'
  LIMIT 25
),
combined AS (
  SELECT doc_id, ticker, section_name, body_text
  FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
  UNION ALL
  SELECT doc_id, ticker, section_name, body_text
  FROM bbc_slice
)
SELECT
  doc_id,
  ticker,
  section_name,
  body_text,
  AI.EMBED(body_text, endpoint => 'text-embedding-005').result AS content_embedding
FROM combined;

-- 2. Stage 1 Hybrid (VECTOR_SEARCH top_k=50 + lexical SEARCH RRF) -> Stage 2 GA AI.RANK (top_n=3)
WITH vector_stage AS (
  SELECT
    base.doc_id,
    base.ticker,
    base.section_name,
    base.body_text,
    distance,
    ROW_NUMBER() OVER (ORDER BY distance ASC) AS vec_rank
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus`,
    'content_embedding',
    (
      SELECT AI.EMBED(
        'Enterprise banking compliance requiring Cloud DLP PII redaction before Regional Model Armor',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
),
lexical_stage AS (
  SELECT
    doc_id,
    ROW_NUMBER() OVER (ORDER BY doc_id ASC) AS lex_rank
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus`
  WHERE SEARCH(body_text, 'DLP OR Model Armor OR banking')
),
fused_top50 AS (
  SELECT
    v.doc_id,
    v.ticker,
    v.section_name,
    v.body_text,
    (1.0 / (60 + v.vec_rank)) + IF(l.lex_rank IS NOT NULL, 1.0 / (60 + l.lex_rank), 0.0) AS rrf_score
  FROM vector_stage AS v
  LEFT JOIN lexical_stage AS l
    ON v.doc_id = l.doc_id
  ORDER BY rrf_score DESC
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 5) AS rerank_score,
  doc_id,
  ticker,
  section_name,
  body_text
FROM AI.RANK(
  (SELECT doc_id, ticker, section_name, body_text FROM fused_top50 LIMIT 50),
  'body_text',
  'Enterprise banking compliance requiring Cloud DLP PII redaction before Regional Model Armor',
  model => 'semantic-ranker-default@latest',
  top_n => 3
)
ORDER BY rank ASC;
