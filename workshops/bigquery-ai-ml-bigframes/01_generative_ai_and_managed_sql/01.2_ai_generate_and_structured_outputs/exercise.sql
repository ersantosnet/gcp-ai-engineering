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
-- Lesson 01.2 Exercise: Structured Defect Extraction from Retail Reviews
-- ============================================================================
-- TODO 1: Replace the baseline projection below with `AI.GENERATE` using
--         `output_schema => 'issue_type STRING, refund_requested BOOL, severity_score INT64, action_summary STRING'`,
--         `endpoint => 'gemini-3.8-flash'`, and `model_params` (`temperature: 0.1`, `max_output_tokens: 160`).
-- TODO 2: Unpack the typed fields directly and inspect `.status` (`status = ''` vs error string) alongside `review_id`.

SELECT
  review_id,
  product_sku,
  category,
  language_code,
  star_rating,
  order_value_usd,
  review_text
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
ORDER BY order_value_usd DESC
LIMIT 6;
