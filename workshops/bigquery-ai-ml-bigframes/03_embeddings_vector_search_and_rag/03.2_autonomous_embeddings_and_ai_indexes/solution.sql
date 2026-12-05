-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 Solution SQL: Separate Autonomous Embeddings, AUTO COLUMNS AI Index & AI.SIMILARITY
-- Namespace: `solution_03_2_*` (disjoint from `demo_03_2_*`)

-- 1. Table A — Autonomous Embeddings (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED`)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_filings_auto` (
  doc_id STRING,
  ticker STRING,
  filing_type STRING,
  section_name STRING,
  body_text STRING,
  body_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
    GENERATED ALWAYS AS (
      AI.EMBED(
        body_text,
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        endpoint => 'text-embedding-005'
      )
    ) STORED OPTIONS (asynchronous = TRUE)
);

INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_filings_auto` (
  doc_id,
  ticker,
  filing_type,
  section_name,
  body_text
)
SELECT
  doc_id,
  ticker,
  filing_type,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`;

-- 2. Table B — Separate Standard Table for `CREATE AI INDEX ... (AUTO COLUMNS)`
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_news_ai_idx` AS
SELECT
  article_id,
  category,
  title,
  article_excerpt
FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
WHERE category IN ('business', 'tech')
LIMIT 80;

CREATE AI INDEX IF NOT EXISTS solution_03_2_news_auto_idx
ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_news_ai_idx`(AUTO COLUMNS);

-- 3. Inspect AI Index Metadata and Background `gc_` Maintenance Jobs
SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.AI_INDEXES`
LIMIT 20;

SELECT
  job_id,
  state,
  creation_time,
  total_slot_ms
FROM `region-${BQ_LOCATION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE STARTS_WITH(job_id, 'gc_')
  AND creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
ORDER BY creation_time DESC
LIMIT 20;

-- 4. Pairwise Filing Deduplication & Semantic Overlap Audit via GA `AI.SIMILARITY`
SELECT
  a.doc_id AS left_doc,
  b.doc_id AS right_doc,
  a.section_name AS left_section,
  b.section_name AS right_section,
  ROUND(AI.SIMILARITY(a.body_text, b.body_text), 5) AS pairwise_similarity
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS a
JOIN `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS b
  ON a.doc_id < b.doc_id
ORDER BY pairwise_similarity DESC
LIMIT 10;
