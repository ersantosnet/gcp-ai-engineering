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
-- Lesson 09.3 Capstone Solution SQL: Multimodal Enterprise Intelligence Agent
-- Uses `solution_` prefixed views so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Create a curated capstone executive brief view (`solution_` prefixed)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_capstone_brief_inputs` AS
SELECT
  chunk_id,
  ticker,
  filing_type,
  section_name,
  start_page,
  end_page,
  content
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`;

-- 2. Multimodal Document Intelligence: raw-docai -> AI.CHUNK_DOCUMENT
SELECT
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 240) AS chunk_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      claim_id,
      object_ref AS ref,
      AI.PARSE_DOCUMENT(
        object_ref,
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        options => JSON '{"schema": "raw-docai"}'
      ) AS parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects`
    WHERE mime_type = 'application/pdf'
    LIMIT 2
  ),
  chunk_size => 600
)
LIMIT 10;

-- 3. Two-Stage RAG: bounded top-50 candidates -> positional AI.RANK (top_n => 5)
WITH candidates AS (
  SELECT
    chunk_id,
    ticker,
    section_name,
    start_page,
    end_page,
    content
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_capstone_brief_inputs`
  WHERE ticker = 'ACME'
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 4) AS rerank_score,
  chunk_id,
  section_name,
  start_page,
  end_page,
  content
FROM AI.RANK(
  (SELECT chunk_id, ticker, section_name, start_page, end_page, content FROM candidates LIMIT 50),
  'content',
  'ACME Q4 operating margin drivers and DLP before Model Armor compliance',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;

-- 4. Zero-Shot TabFM 1.1 risk scoring (n_ensembles => 8)
WITH train_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
),
eval_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  LIMIT 10
)
SELECT *
FROM AI.PREDICT(
  (SELECT * FROM train_cohort),
  (SELECT * FROM eval_cohort),
  label_col => 'default_label',
  n_ensembles => 8
)
LIMIT 10;

-- 5. Read-Only Agent Analytics Telemetry Rollup (`agent_events`)
SELECT
  COALESCE(agent, 'bq_ai_multimodal_capstone_workflow') AS agent_name,
  COALESCE(event_type, 'INFO') AS event_type,
  COUNT(*) AS event_count
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name, event_type
ORDER BY event_count DESC
LIMIT 20;
