-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 Exercise SQL: Autonomous Embeddings, Separate AI Index & AI.SIMILARITY
-- Objective:
--   1. Create `${PROJECT_ID}.${BQ_DATASET}.exercise_03_2_filings_auto` with an autonomous
--      `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS (asynchronous = TRUE)` column.
--   2. Create a SEPARATE standard table `${PROJECT_ID}.${BQ_DATASET}.exercise_03_2_news_ai_idx`
--      and attach `CREATE AI INDEX ... (AUTO COLUMNS)` without colliding with Table 1.
--   3. Deduplicate candidate filing sections using pairwise `AI.SIMILARITY`.

-- TODO 1: Replace this preview query with an autonomous-embedding table DDL + INSERT
SELECT
  doc_id,
  ticker,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
LIMIT 5;

-- TODO 2: Query pairwise `AI.SIMILARITY(a.body_text, b.body_text)` where `a.doc_id < b.doc_id`
-- to spot semantically overlapping disclosures across `capital_markets_filings`.
SELECT
  a.doc_id AS left_doc,
  b.doc_id AS right_doc,
  a.section_name AS left_section,
  b.section_name AS right_section
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS a
JOIN `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS b
  ON a.doc_id < b.doc_id
LIMIT 10;
