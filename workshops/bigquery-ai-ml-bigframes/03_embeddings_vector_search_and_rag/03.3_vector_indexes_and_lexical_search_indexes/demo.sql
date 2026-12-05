-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 Demo SQL: Vector Indexes (IVF & TREE_AH) & Lexical Search Indexes
-- Vertical: Capital Markets & Equity Research
-- Namespace: `demo_03_3_*` (disjoint from `solution_03_3_*`)

-- 1. Materialize a 5,050-row embedded filings table for IVF Vector Index + Co-located Search Index
-- Empirically verified BigQuery lock: CREATE VECTOR INDEX (IVF and TREE_AH) requires >= 5,000 rows.
-- Generating deterministic 8-dim unit-normalized vectors via UNNEST(GENERATE_ARRAY(1, 5050)) costs 0 LLM tokens.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf` AS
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
    ELSE FORMAT('DOC-SYN-%05d', seq_id)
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

-- 2. Create IVF Vector Index with STORING(ticker, section_name) for pre-filtering
CREATE OR REPLACE VECTOR INDEX demo_03_3_ivf_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`(content_embedding)
STORING(ticker, section_name)
OPTIONS (
  index_type = 'IVF',
  distance_type = 'COSINE'
);

-- 3. Co-locate a Lexical SEARCH INDEX on the SAME table (allowed with VECTOR INDEX!)
CREATE SEARCH INDEX IF NOT EXISTS demo_03_3_lex_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`(body_text)
OPTIONS (
  analyzer = 'LOG_ANALYZER'
);

-- 4. Separate table demonstrating Google ScaNN TREE_AH Vector Index with STORING()
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_tree_ah` AS
SELECT
  doc_id,
  ticker,
  filing_type,
  section_name,
  body_text,
  content_embedding
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`;

CREATE OR REPLACE VECTOR INDEX demo_03_3_tree_ah_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_tree_ah`(content_embedding)
STORING(ticker, filing_type)
OPTIONS (
  index_type = 'TREE_AH',
  distance_type = 'COSINE'
);

-- 5. Debug lexical tokenization via TEXT_ANALYZE (LOG_ANALYZER vs. PATTERN_ANALYZER vs. NO_OP_ANALYZER)
SELECT
  doc_id,
  ticker,
  TEXT_ANALYZE(body_text, analyzer => 'LOG_ANALYZER') AS log_tokens,
  TEXT_ANALYZE(
    body_text,
    analyzer => 'PATTERN_ANALYZER',
    analyzer_options => '{"patterns": ["[A-Z]{2,6}|[0-9]+%"]}'
  ) AS pattern_tokens,
  TEXT_ANALYZE(doc_id, analyzer => 'NO_OP_ANALYZER') AS exact_id_token
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`
ORDER BY doc_id ASC
LIMIT 5;

-- 6. Exact lexical lookup via SEARCH() over indexed text
SELECT
  doc_id,
  ticker,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`
WHERE SEARCH(body_text, 'gross margin')
ORDER BY doc_id ASC
LIMIT 10;

-- 7. Inspect Vector Index and Search Index Governance Views
SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
LIMIT 20;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS`
LIMIT 50;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS`
LIMIT 50;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.SEARCH_INDEXES`
LIMIT 20;
