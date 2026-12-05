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
-- Lesson 09.1 Solution: Curated Semantic View & Verified Data Agent KPI Query
-- ============================================================================

-- 1. Curated semantic view for persistent BigQuery Data Agent (`solution_` prefixed)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view` AS
SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd,
  CASE
    WHEN arr_usd >= 200000.0 THEN 'CRITICAL'
    WHEN arr_usd >= 100000.0 THEN 'ELEVATED'
    ELSE 'STANDARD'
  END AS arr_risk_segment,
  ticket_text
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`;

-- 2. Priority 1 Verified Query: ARR risk rollup for Conversational Analytics Data Agent
SELECT
  customer_tier,
  arr_risk_segment,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_impacted_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view`
GROUP BY customer_tier, arr_risk_segment
ORDER BY total_impacted_arr_usd DESC
LIMIT 10;

-- 3. Schema profile to seed Knowledge Catalog glossary terms (Priority 2 context)
SELECT
  table_name,
  column_name,
  data_type,
  is_nullable
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name IN ('support_tickets', 'sec_filings_parsed')
ORDER BY table_name, ordinal_position
LIMIT 20;
