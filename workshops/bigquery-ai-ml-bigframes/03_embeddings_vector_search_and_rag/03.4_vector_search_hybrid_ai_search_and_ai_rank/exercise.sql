-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 Exercise SQL: Two-Stage Hybrid Retrieval & Positional GA AI.RANK
-- Objective:
--   1. Retrieve up to 50 candidate passages via `VECTOR_SEARCH` + lexical `SEARCH` (RRF).
--   2. Rerank those <= 50 candidates into top-3 precision passages using GA `AI.RANK`
--      with POSITIONAL `'body_text'` and `'query'` arguments (never `query =>` or `text_col =>`).

-- TODO 1: Build an embedded corpus table `${PROJECT_ID}.${BQ_DATASET}.exercise_03_4_corpus`
-- and fuse `VECTOR_SEARCH(..., top_k => 50)` with `SEARCH(body_text, 'DLP OR Model Armor OR residency')`.
SELECT
  doc_id,
  ticker,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
LIMIT 50;

-- TODO 2: Pass the top-50 candidate subquery into `AI.RANK((SELECT ... LIMIT 50), 'body_text', '...', model => 'semantic-ranker-default@latest', top_n => 3)`.
SELECT
  doc_id,
  ticker,
  section_name
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
WHERE SEARCH(body_text, 'DLP OR Model Armor OR residency')
LIMIT 10;
