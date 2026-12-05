-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 09.3 Capstone Exercise SQL: Multimodal RAG + TimesFM 3.0 + Telemetry
-- ============================================================================
-- TODO 1: Chain `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')`
--         into `AI.CHUNK_DOCUMENT` over `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects`.
-- TODO 2: Cap candidate passages from `sec_filings_parsed` with `LIMIT 50` and rerank
--         using positional `AI.RANK((SELECT ... FROM candidates LIMIT 50), 'content', '<query>', top_n => 5)`.
-- TODO 3: Add a read-only `agent_events` telemetry rollup query capped at `LIMIT 20`.

SELECT
  chunk_id,
  ticker,
  section_name,
  start_page,
  end_page,
  content
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
WHERE ticker = 'ACME'
LIMIT 5;
