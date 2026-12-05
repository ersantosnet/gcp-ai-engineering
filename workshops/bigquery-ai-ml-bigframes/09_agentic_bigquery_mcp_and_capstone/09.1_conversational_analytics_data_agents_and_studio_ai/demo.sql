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
-- Lesson 09.1 Demo: Conversational Analytics, Data Agents & Studio AI
-- Vertical: Cross-Industry Curated Semantic Layer (`support_tickets`,
--           `v_ecommerce_products`, `sec_filings_parsed`)
-- ============================================================================

-- 1. Create a curated semantic view backing a persistent BigQuery Data Agent
--    (Prefixed with `demo_` so concurrent runs never collide with `solution_`.)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_enterprise_kpi_semantic_view` AS
SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd,
  CASE
    WHEN arr_usd >= 150000.0 THEN 'strategic_tier'
    WHEN arr_usd >= 50000.0 THEN 'mid_market_tier'
    ELSE 'growth_tier'
  END AS arr_band,
  ticket_text
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`;

-- 2. Priority 1 Verified Query pattern (deterministic KPI rollup with explicit cap)
SELECT
  customer_tier,
  COUNT(*) AS open_ticket_count,
  ROUND(SUM(arr_usd), 2) AS impacted_arr_usd,
  ROUND(AVG(arr_usd), 2) AS avg_ticket_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_enterprise_kpi_semantic_view`
GROUP BY customer_tier
ORDER BY impacted_arr_usd DESC
LIMIT 10;

-- 3. Retail catalog margin KPI view query (Conversational Analytics & Data Canvas)
SELECT
  department,
  category,
  COUNT(*) AS sku_count,
  ROUND(AVG(retail_price), 2) AS avg_retail_price_usd,
  ROUND(AVG(SAFE_DIVIDE(retail_price - cost, retail_price)) * 100.0, 2) AS avg_gross_margin_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price > 0
GROUP BY department, category
ORDER BY sku_count DESC
LIMIT 10;

-- 4. Table & Dataset Insights metadata discovery (Knowledge Catalog / INFORMATION_SCHEMA)
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN (
  'support_tickets',
  'v_ecommerce_products',
  'sec_filings_parsed',
  'energy_iot_grid_telemetry',
  'banking_customer_narratives_pii',
  'agent_events'
)
ORDER BY table_name;

-- 5. Automated table-insight executive brief using managed AI.GENERATE (no 'DEFAULT' literal)
SELECT
  section_name,
  AI.GENERATE(
    CONCAT(
      'Write one concise executive takeaway (<= 20 words) suitable for a Data Canvas insights card: ',
      content
    ),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 48}}'
  ).result AS insight_headline
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
ORDER BY chunk_id
LIMIT 3;
