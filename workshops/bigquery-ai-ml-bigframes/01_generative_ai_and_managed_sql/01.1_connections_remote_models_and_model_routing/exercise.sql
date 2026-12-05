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
-- Lesson 01.1 Exercise: Governed Model Routing for Retail Support & Catalogs
-- ============================================================================
-- TODO 1: Create a persistent remote model named `solution_retail_router_lite`
--         bound to `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` using
--         endpoint `'gemini-3.5-flash-lite'`.
-- TODO 2: Query `${PROJECT_ID}.${BQ_DATASET}.support_tickets` and route rows
--         with `arr_usd >= 150000` to `'gemini-4-argon'` and lower-ARR rows to
--         `'gemini-3.5-flash-lite'` using `AI.GENERATE` by omitting `connection_id`
--         for the implicit default connection (never pass a literal DEFAULT string).

SELECT
  ticket_id,
  customer_tier,
  arr_usd,
  CASE
    WHEN arr_usd >= 150000.0 THEN 'gemini-4-argon'
    ELSE 'gemini-3.5-flash-lite'
  END AS target_model_tier,
  ticket_text
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
ORDER BY arr_usd DESC
LIMIT 5;
