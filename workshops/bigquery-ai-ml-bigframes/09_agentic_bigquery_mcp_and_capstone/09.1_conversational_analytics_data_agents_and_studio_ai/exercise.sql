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
-- Lesson 09.1 Exercise: Curated Semantic View & Verified Data Agent KPI Query
-- ============================================================================
-- TODO 1: Create a curated view `${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view`
--         exposing `support_tickets` with an `arr_risk_segment` column
--         ('CRITICAL' when arr_usd >= 200000, 'ELEVATED' when arr_usd >= 100000, else 'STANDARD').
-- TODO 2: Write a deterministic Priority 1 Verified Query summarizing ticket counts and
--         impacted ARR by `customer_tier` and `arr_risk_segment`, ordered by ARR descending
--         with `LIMIT 10`.
-- TODO 3: Profile column metadata for `support_tickets` via `INFORMATION_SCHEMA.COLUMNS`
--         to seed a Knowledge Catalog glossary draft.

SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
ORDER BY arr_usd DESC
LIMIT 5;
