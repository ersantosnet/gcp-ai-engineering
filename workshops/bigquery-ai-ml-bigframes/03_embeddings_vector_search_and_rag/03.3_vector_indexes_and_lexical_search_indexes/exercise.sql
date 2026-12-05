-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 Exercise SQL: Co-Located TREE_AH Vector Index + PATTERN_ANALYZER Search Index
-- Objective:
--   1. Create `${PROJECT_ID}.${BQ_DATASET}.exercise_03_3_research_indexed` with >= 5,000 rows
--      (e.g., 5,050 rows via `UNNEST(GENERATE_ARRAY(1, 5050))` with deterministic 8-dim unit vectors,
--      since BigQuery enforces a 5,000-row minimum for `CREATE VECTOR INDEX`).
--   2. Attach BOTH a `TREE_AH` `CREATE VECTOR INDEX` with `STORING(ticker, section_name)`
--      and a `PATTERN_ANALYZER` `CREATE SEARCH INDEX` on the same table.
--   3. Compare `LOG_ANALYZER` vs. `PATTERN_ANALYZER` output with `TEXT_ANALYZE`.

-- TODO 1: Replace this preview with a 5,050-row embedded table DDL + TREE_AH VECTOR INDEX + SEARCH INDEX
SELECT
  doc_id,
  ticker,
  filing_type,
  section_name,
  body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
LIMIT 5;

-- TODO 2: Run `TEXT_ANALYZE` with `PATTERN_ANALYZER` and `SEARCH(body_text, 'ACME')`
SELECT
  doc_id,
  ticker,
  TEXT_ANALYZE(body_text, analyzer => 'LOG_ANALYZER') AS baseline_tokens
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
LIMIT 5;
