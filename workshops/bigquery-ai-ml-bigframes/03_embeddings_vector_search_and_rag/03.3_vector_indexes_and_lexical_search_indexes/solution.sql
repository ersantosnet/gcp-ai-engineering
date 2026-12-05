-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 Solution SQL: Co-Located TREE_AH + PATTERN_ANALYZER Indexing & Governance
-- Namespace: `solution_03_3_*` (disjoint from `demo_03_3_*`)

-- 1. Build 5,050-row embedded filings table for co-located TREE_AH + PATTERN_ANALYZER indexes
-- Satisfies BigQuery's empirically verified >= 5,000-row minimum for CREATE VECTOR INDEX at zero LLM cost.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed` AS
WITH seeded AS (
  SELECT
    ROW_NUMBER() OVER (ORDER BY doc_id) - 1 AS slot_idx,
    COUNT(*) OVER () AS n_seed,
    doc_id AS base_doc_id,
    ticker AS base_ticker,
    filing_type,
    section_name,
    body_text
  FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
)
SELECT
  CASE
    WHEN seq_id <= s.n_seed THEN s.base_doc_id
    ELSE FORMAT('DOC-SOL-%05d', seq_id)
  END AS doc_id,
  CASE
    WHEN seq_id <= s.n_seed THEN s.base_ticker
    ELSE ['ACME', 'VRTX', 'CLD9', 'FINX', 'QANT'][OFFSET(MOD(seq_id, 5))]
  END AS ticker,
  s.filing_type,
  s.section_name,
  CASE
    WHEN seq_id <= s.n_seed THEN s.body_text
    ELSE CONCAT(
      ['ACME', 'VRTX', 'CLD9', 'FINX', 'QANT'][OFFSET(MOD(seq_id, 5))],
      ' Q4 filing note #',
      CAST(seq_id AS STRING),
      ': ',
      s.body_text
    )
  END AS body_text,
  [
    COS(seq_id * 0.13) / 2.0,
    SIN(seq_id * 0.13) / 2.0,
    COS(seq_id * 0.29) / 2.0,
    SIN(seq_id * 0.29) / 2.0,
    COS(seq_id * 0.47) / 2.0,
    SIN(seq_id * 0.47) / 2.0,
    COS(seq_id * 0.71) / 2.0,
    SIN(seq_id * 0.71) / 2.0
  ] AS content_embedding
FROM UNNEST(GENERATE_ARRAY(1, 5050)) AS seq_id
JOIN seeded AS s
  ON MOD(seq_id - 1, s.n_seed) = s.slot_idx;

-- 2. Attach Google ScaNN TREE_AH Vector Index with STORING(ticker, section_name)
CREATE OR REPLACE VECTOR INDEX solution_03_3_tree_ah_idx
ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`(content_embedding)
STORING(ticker, section_name)
OPTIONS (
  index_type = 'TREE_AH',
  distance_type = 'COSINE'
);

-- 3. Attach PATTERN_ANALYZER Lexical Search Index on the SAME table
CREATE SEARCH INDEX IF NOT EXISTS solution_03_3_pattern_lex_idx
ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`(body_text)
OPTIONS (
  analyzer = 'PATTERN_ANALYZER',
  analyzer_options = '{"patterns": ["[A-Z]{2,6}|[0-9]+%|[A-Za-z0-9_-]{3,}"]}'
);

-- 4. Verify tokenizer behavior with TEXT_ANALYZE and exact matching with SEARCH
SELECT
  doc_id,
  ticker,
  ARRAY_LENGTH(TEXT_ANALYZE(body_text, analyzer => 'LOG_ANALYZER')) AS log_token_count,
  TEXT_ANALYZE(
    body_text,
    analyzer => 'PATTERN_ANALYZER',
    analyzer_options => '{"patterns": ["[A-Z]{2,6}|[0-9]+%"]}'
  ) AS financial_pattern_tokens,
  SEARCH(body_text, 'ACME OR EBITDA OR DLP') AS matched_exact_terms
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`
ORDER BY doc_id ASC
LIMIT 10;

-- 5. Audit Vector Index Metadata, STORING() Columns, and Options
SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
WHERE table_name = 'solution_03_3_research_indexed'
LIMIT 10;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS`
WHERE table_name = 'solution_03_3_research_indexed'
LIMIT 20;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS`
WHERE table_name = 'solution_03_3_research_indexed'
LIMIT 20;
