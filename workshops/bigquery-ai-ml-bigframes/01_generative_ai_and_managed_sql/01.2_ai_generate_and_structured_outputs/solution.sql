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
-- Lesson 01.2 Solution: Structured Defect Extraction & AI.GENERATE_TABLE
-- Uses `solution_` prefixed model names to avoid concurrent collisions.
-- ============================================================================

-- 1. Structured extraction via AI.GENERATE with constrained output_schema
WITH extracted AS (
  SELECT
    review_id,
    product_sku,
    category,
    language_code,
    order_value_usd,
    AI.GENERATE(
      CONCAT(
        'Extract structured retail quality-control fields (in English) from this review: ',
        review_text
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'issue_type STRING, refund_requested BOOL, severity_score INT64, action_summary STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'
    ) AS qc
  FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
  LIMIT 6
)
SELECT
  review_id,
  product_sku,
  category,
  language_code,
  order_value_usd,
  qc.issue_type,
  qc.refund_requested,
  qc.severity_score,
  qc.action_summary,
  qc.status
FROM extracted
ORDER BY qc.severity_score DESC;

-- 2. Register solution remote model and flatten structured output via AI.GENERATE_TABLE
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_gemini_table_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
);

SELECT
  review_id,
  category,
  issue_type,
  refund_requested,
  severity_score,
  status
FROM AI.GENERATE_TABLE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_gemini_table_model`,
  (
    SELECT
      review_id,
      category,
      CONCAT('Classify defect type, refund intent, and severity 1-5 for: ', review_text) AS prompt
    FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
    LIMIT 6
  ),
  STRUCT(
    'issue_type STRING, refund_requested BOOL, severity_score INT64' AS output_schema,
    0.1 AS temperature,
    128 AS max_output_tokens
  )
)
ORDER BY severity_score DESC;
