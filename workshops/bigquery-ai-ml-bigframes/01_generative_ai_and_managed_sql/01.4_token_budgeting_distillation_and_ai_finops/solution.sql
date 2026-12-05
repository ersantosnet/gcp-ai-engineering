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
-- Lesson 01.4 Solution: Pre-Flight Token Budget & MINIMIZE_COST Triage
-- ============================================================================

-- 1. Pre-flight token count on support_tickets before running bulk inference
WITH ticket_tokens AS (
  SELECT
    ticket_id,
    customer_tier,
    AI.COUNT_TOKENS(
      CONCAT('Classify escalation urgency and domain for ticket: ', ticket_text),
      endpoint => 'gemini-3.5-flash-lite'
    ) AS tok
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
)
SELECT
  COUNT(*) AS ticket_count,
  SUM(tok.result) AS total_input_tokens,
  ROUND(AVG(tok.result), 1) AS avg_input_tokens
FROM ticket_tokens;

-- 2. Embedding-backed MINIMIZE_COST boolean triage above the empirical 1,600-row minimum floor
--    (Lookup CTE join avoids inline CASE / `$case_with_value` expression inlining.)
WITH ticket_templates AS (
  SELECT
    0 AS bucket,
    TRUE AS expected_urgent,
    'Production BigQuery job OOM failure blocking SLA pipeline' AS base_text,
    [0.95, 0.05, 0.90, 0.10, 0.85, 0.15, 0.92, 0.08] AS ticket_embedding
  UNION ALL
  SELECT
    1,
    FALSE,
    'Requesting documentation link for quarterly BI dashboard setup',
    [0.05, 0.95, 0.10, 0.90, 0.15, 0.85, 0.08, 0.92]
),
scaled_tickets AS (
  SELECT
    idx AS ticket_num,
    t.expected_urgent,
    CONCAT(t.base_text, ' #', CAST(idx AS STRING)) AS ticket_text,
    t.ticket_embedding
  FROM UNNEST(GENERATE_ARRAY(1, 1700)) AS idx
  INNER JOIN ticket_templates AS t
    ON MOD(idx, 2) = t.bucket
),
distilled_triage AS (
  SELECT
    expected_urgent,
    AI.IF(
      ('Does this ticket describe a production failure, OOM, or outage risk?', ticket_text),
      embeddings => ticket_embedding,
      optimization_mode => 'MINIMIZE_COST'
    ) AS is_urgent_outage_risk
  FROM scaled_tickets
)
SELECT
  expected_urgent,
  is_urgent_outage_risk,
  COUNT(*) AS ticket_rows
FROM distilled_triage
GROUP BY expected_urgent, is_urgent_outage_risk
ORDER BY ticket_rows DESC
LIMIT 10;
