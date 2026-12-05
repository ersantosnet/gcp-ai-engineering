-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 Demo SQL: Autonomous Embeddings, CREATE AI INDEX & AI.SIMILARITY
-- Vertical: Capital Markets & Equity Research
-- Namespace: `demo_03_2_*` (disjoint tables for autonomous embeddings vs. CREATE AI INDEX)

-- 1. Table A — Autonomous Embeddings (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED`)
-- Never create a `CREATE AI INDEX` on this same table (mutual exclusivity).
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_emb` (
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

-- Explicit column list required so BigQuery computes `body_embedding` asynchronously
INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_emb` (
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

-- 2. Table B — Separate Standard Table for Managed `CREATE AI INDEX` (explicit 1..50 STRING cols)
-- Scales up to 1M rows on-demand or 100M rows with a BACKGROUND slot reservation.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_bbc_ai_idx_corpus` AS
SELECT
  article_id,
  category,
  title,
  article_excerpt
FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
WHERE category = 'business'
LIMIT 100;

CREATE AI INDEX IF NOT EXISTS demo_03_2_bbc_ai_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_bbc_ai_idx_corpus`(title, article_excerpt);

-- 3. Table C — Separate Ephemeral Standard Table demonstrating `AUTO COLUMNS` + `DROP AI INDEX`
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_cols` AS
SELECT
  doc_id,
  ticker,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`;

CREATE AI INDEX IF NOT EXISTS demo_03_2_filings_auto_ai_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_cols`(AUTO COLUMNS);

DROP AI INDEX IF EXISTS demo_03_2_filings_auto_ai_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_cols`;

-- 4. Inspect AI Index Metadata Views (`INFORMATION_SCHEMA.AI_INDEXES` & `AI_INDEX_COLUMNS`)
SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.AI_INDEXES`
LIMIT 20;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.AI_INDEX_COLUMNS`
LIMIT 50;

-- 5. Monitor Asynchronous Background Maintenance Jobs (`STARTS_WITH(job_id, 'gc_')`)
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

-- 6. Zero-Index Ad-Hoc Semantic Similarity (`AI.SIMILARITY`, GA)
SELECT
  doc_id,
  ticker,
  section_name,
  ROUND(
    AI.SIMILARITY(
      body_text,
      'Gross margin expansion, Adjusted EBITDA growth, and inference unit cost reduction'
    ),
    5
  ) AS similarity_score
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
ORDER BY similarity_score DESC
LIMIT 10;
