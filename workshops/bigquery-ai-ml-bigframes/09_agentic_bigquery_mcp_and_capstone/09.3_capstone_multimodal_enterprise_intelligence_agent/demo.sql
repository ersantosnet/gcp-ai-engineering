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
-- Lesson 09.3 Capstone Demo SQL: Multimodal Enterprise Intelligence Pipeline
-- Unites: ObjectRef + AI.PARSE_DOCUMENT(raw-docai) -> AI.CHUNK_DOCUMENT,
--         Two-Stage RAG (LIMIT 50 -> positional AI.RANK top_n => 5),
--         TabFM 1.1 (AI.PREDICT), TimesFM 3.0 (AI.FORECAST), and agent_events
-- ============================================================================

-- 1. Multimodal Document Intelligence: ObjectRef -> AI.PARSE_DOCUMENT(raw-docai) -> AI.CHUNK_DOCUMENT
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

-- 2. Two-Stage RAG: Bounded top-50 candidate pool -> GA positional AI.RANK (top_n => 5)
WITH candidates AS (
  SELECT
    chunk_id,
    ticker,
    section_name,
    start_page,
    end_page,
    content
  FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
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
  'ACME Q4 gross margin expansion, multimodal AI revenue, and DLP governance',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;

-- 3. Zero-Shot Tabular Foundation Model (TabFM 1.1, n_ensembles => 8 <= 32 cap)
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

-- 4. Multivariate Energy Grid Forecast (TimesFM 3.0 unified history + future horizon table)
WITH history_rows AS (
  SELECT
    ts,
    substation_id,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
),
future_rows AS (
  SELECT
    TIMESTAMP_ADD(max_ts, INTERVAL step_hr HOUR) AS ts,
    substation_id,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (MOD(step_hr, 24) - 8) / 24.0), 2) AS temp_c
  FROM (
    SELECT substation_id, MAX(ts) AS max_ts
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    GROUP BY substation_id
  )
  CROSS JOIN UNNEST(GENERATE_ARRAY(1, 6)) AS step_hr
),
unified_grid AS (
  SELECT * FROM history_rows
  UNION ALL
  SELECT * FROM future_rows
)
SELECT
  ts,
  substation_id,
  load_mw,
  solar_mw,
  time_series_type,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM unified_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c'],
  id_cols => ['substation_id'],
  horizon => 6,
  confidence_level => 0.90
)
LIMIT 12;

-- 5. BigQuery Agent Analytics Telemetry Check (`agent_events`)
SELECT
  COALESCE(agent, 'bq_ai_multimodal_capstone_workflow') AS agent_name,
  COALESCE(event_type, 'INFO') AS event_type,
  COUNT(*) AS event_count,
  MAX(timestamp) AS latest_event_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name, event_type
ORDER BY event_count DESC
LIMIT 20;
