-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 Exercise SQL: Asymmetric Retrieval Embeddings & Metric Comparison
-- Objective:
--   1. Generate embeddings over `v_bbc_articles` (business category) using `text-embedding-005`
--      and `gemini-embedding-2` (filtering `status = ''`).
--   2. Embed an equity research query and rank articles with `ML.DISTANCE` across
--      'COSINE', 'EUCLIDEAN', and 'MANHATTAN' ('DOT_PRODUCT' applies to VECTOR_SEARCH / CREATE VECTOR INDEX).

-- TODO 1: Replace the projection below to create `${PROJECT_ID}.${BQ_DATASET}.exercise_03_1_bbc_emb`
-- with `AI.EMBED(CONCAT(title, ': ', article_excerpt), endpoint => 'text-embedding-005')`.
SELECT
  article_id,
  category,
  title,
  SUBSTR(article_excerpt, 1, 200) AS preview_text
FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
WHERE category = 'business'
LIMIT 10;

-- TODO 2: Compare `ML.DISTANCE(q_emb, doc_emb, 'COSINE')`, `'EUCLIDEAN'`, and `'MANHATTAN'`
-- and verify that unit-normalized embeddings preserve identical rank order across COSINE and EUCLIDEAN.
SELECT
  doc_id,
  ticker,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
LIMIT 5;
