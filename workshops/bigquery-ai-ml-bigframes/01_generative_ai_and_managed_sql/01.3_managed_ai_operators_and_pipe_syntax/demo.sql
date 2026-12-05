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
-- Lesson 01.3 Demo: Managed AI Operators & GoogleSQL Pipe Syntax (|>)
-- Vertical: Retail & Global E-Commerce (`retail_multilingual_reviews`)
-- ============================================================================

-- 1. Inline multilingual translation using GA AI.TRANSLATE (end-user credentials; no connection_id)
SELECT
  review_id,
  category,
  language_code,
  review_text,
  IF(
    language_code = 'en',
    review_text,
    AI.TRANSLATE(review_text, target_language => 'en')
  ) AS review_en
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
ORDER BY review_id
LIMIT 6;

-- 2. Single-STRUCT AI.IF((...)) filtering + AI.SCORE((...)) urgency ranking + AI.CLASSIFY
SELECT
  review_id,
  category,
  star_rating,
  order_value_usd,
  AI.CLASSIFY(
    review_text,
    categories => [
      STRUCT('sizing' AS category, 'Fit, dimensions, runs tight or loose' AS description),
      STRUCT('quality' AS category, 'Broken part, frayed material, firmware failure' AS description),
      STRUCT('packaging' AS category, 'Missing accessory or damaged box' AS description),
      STRUCT('positive' AS category, 'Satisfied customer praise with no complaint' AS description)
    ],
    endpoint => 'gemini-3.5-flash-lite'
  ) AS review_theme,
  AI.SCORE(
    ('Rate refund escalation urgency from 1 (happy customer) to 5 (immediate refund risk):', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ) AS urgency_score
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
WHERE AI.IF(
  ('Does this review report a product defect, fit issue, or missing item?', review_text),
  endpoint => 'gemini-3.5-flash-lite'
)
ORDER BY urgency_score DESC
LIMIT 10;

-- 3. End-to-end linear GoogleSQL pipe chain (|>) combining AI.TRANSLATE, AI.CLASSIFY,
--    AI.SCORE((...)), and bounded AI.AGG (<= 1,000 groups, 10,000-token output cap/group)
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
|> WHERE review_text IS NOT NULL
|> EXTEND IF(
     language_code = 'en',
     review_text,
     AI.TRANSLATE(review_text, target_language => 'en')
   ) AS review_en
|> EXTEND AI.CLASSIFY(
     review_en,
     categories => ['sizing', 'quality', 'packaging', 'positive'],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS complaint_topic
|> EXTEND AI.SCORE(
     ('Score operational urgency from 1.0 (low) to 10.0 (critical):', review_en),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS urgency_score
|> AGGREGATE
     COUNT(*) AS review_count,
     ROUND(AVG(urgency_score), 2) AS avg_urgency,
     ROUND(SUM(order_value_usd), 2) AS impacted_gmv_usd,
     AI.AGG(
       review_en,
       'Summarize customer themes and one merchandising action in 2 concise sentences.',
       endpoint => 'gemini-3.8-flash'
     ) AS executive_brief
   GROUP BY complaint_topic
|> ORDER BY avg_urgency DESC
|> LIMIT 10;
