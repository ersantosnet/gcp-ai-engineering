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
-- Lesson 01.1 Solution: Governed Model Routing for Retail Support & Catalogs
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Register dedicated remote models for fast triage and deep enterprise reasoning
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_retail_router_lite`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.5-flash-lite'
);

CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_retail_router_pro`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-4-argon'
);

-- 2. Audit the backing retail support table via INFORMATION_SCHEMA.TABLES
--    (BigQuery exposes registered models via `bigquery.Client.list_models()` / `bq ls --models`.)
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name = 'support_tickets'
ORDER BY table_name;

-- 3. Tiered support-ticket routing: high-ARR tickets -> gemini-4-argon, standard -> gemini-3.5-flash-lite
WITH high_arr AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    'gemini-4-argon' AS routed_model,
    AI.GENERATE(
      CONCAT('Write a 1-sentence executive mitigation plan for this Enterprise ticket: ', ticket_text),
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      endpoint => 'gemini-4-argon',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 96}}'
    ).result AS mitigation_brief
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
  WHERE arr_usd >= 150000.0
),
standard_arr AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    'gemini-3.5-flash-lite' AS routed_model,
    AI.GENERATE(
      CONCAT('Write a 1-sentence support triage note for this ticket: ', ticket_text),
      endpoint => 'gemini-3.5-flash-lite',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 64}}'
    ).result AS mitigation_brief
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
  WHERE arr_usd < 150000.0
)
SELECT * FROM high_arr
UNION ALL
SELECT * FROM standard_arr
ORDER BY arr_usd DESC
LIMIT 10;
