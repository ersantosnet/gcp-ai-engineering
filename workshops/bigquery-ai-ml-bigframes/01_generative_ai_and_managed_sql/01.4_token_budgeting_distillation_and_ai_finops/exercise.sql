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
-- Lesson 01.4 Exercise: Pre-Flight Token Budget & MINIMIZE_COST Triage
-- ============================================================================
-- TODO 1: Add an `AI.COUNT_TOKENS(..., endpoint => 'gemini-3.5-flash-lite').result`
--         pre-flight audit over `support_tickets`.
-- TODO 2: Supply >= 1,600 input rows (BigQuery's empirical MINIMIZE_COST floor; ~3,000+
--         recommended in production) with `ARRAY<FLOAT64>` embeddings (`embeddings => ticket_embedding`,
--         `optimization_mode => 'MINIMIZE_COST'`) into `AI.IF((...))` or `AI.CLASSIFY` and
--         aggregate outputs so `LIMIT` cannot shrink input below 1,600 rows.

SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd,
  LENGTH(ticket_text) AS char_len
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
ORDER BY arr_usd DESC
LIMIT 5;
