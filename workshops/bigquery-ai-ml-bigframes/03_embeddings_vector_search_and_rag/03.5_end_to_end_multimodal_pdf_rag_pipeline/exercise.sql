-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.5 Exercise SQL: End-to-End 10-K PDF RAG Pipeline
-- Objective:
--   1. Parse `sec_10k_acme_q4.pdf` using `AI.PARSE_DOCUMENT(..., connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}', options => JSON '{"schema": "raw-docai"}')`
--      and chunk with `AI.CHUNK_DOCUMENT`.
--   2. Embed chunks, run Stage 1 `VECTOR_SEARCH` (`top_k => 50`) -> Stage 2 positional `AI.RANK` (`top_n => 5`).
--   3. Generate a cited research answer with `AI.GENERATE(..., endpoint => 'gemini-3.8-flash', output_schema => ...)`.

-- TODO 1: Replace this preview with `AI.PARSE_DOCUMENT` (`raw-docai`) -> `AI.CHUNK_DOCUMENT` -> `AI.EMBED`
SELECT
  chunk_id,
  ticker,
  section_name,
  start_page,
  end_page,
  content
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
LIMIT 10;

-- TODO 2: Add Stage 1 `VECTOR_SEARCH` (`top_k => 50`), Stage 2 positional `AI.RANK` (`top_n => 5`),
-- and grounded `AI.GENERATE` with page citations (guarded by Cloud DLP v2 -> Regional Model Armor in `exercise.py`).
SELECT
  chunk_id,
  start_page,
  end_page,
  LENGTH(content) AS char_len
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
ORDER BY chunk_id ASC
LIMIT 10;
