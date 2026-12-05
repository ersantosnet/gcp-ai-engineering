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
-- Lesson 01.4 Demo: Token Budgeting (AI.COUNT_TOKENS), Deduplication & Distillation
-- Vertical: Retail & Global E-Commerce (`v_ecommerce_products`, `retail_multilingual_reviews`)
-- ============================================================================

-- 1. Pre-flight token audit with AI.COUNT_TOKENS (returns STRUCT<result INT64, full_response JSON>)
WITH token_audit AS (
  SELECT
    review_id,
    category,
    AI.COUNT_TOKENS(
      CONCAT('Classify defect type and urgency for retail review: ', review_text),
      endpoint => 'gemini-3.8-flash'
    ) AS token_info
  FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
  LIMIT 25
)
SELECT
  COUNT(*) AS audited_rows,
  SUM(token_info.result) AS total_prompt_tokens,
  ROUND(AVG(token_info.result), 1) AS avg_tokens_per_row,
  MAX(token_info.result) AS max_tokens_per_row
FROM token_audit;

-- 2. CTE Deduplication: call AI.GENERATE once per distinct (department, category), then JOIN back
WITH distinct_categories AS (
  SELECT DISTINCT
    department,
    category
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
  WHERE category IS NOT NULL
  ORDER BY department, category
  LIMIT 8
),
enriched_categories AS (
  SELECT
    department,
    category,
    AI.GENERATE(
      CONCAT('Provide a 6-word merchandising positioning tagline for ', department, ' - ', category),
      endpoint => 'gemini-3.5-flash-lite',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 32}}'
    ).result AS positioning_tagline
  FROM distinct_categories
)
SELECT
  p.product_id,
  p.brand,
  p.department,
  p.category,
  e.positioning_tagline
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products` AS p
INNER JOIN enriched_categories AS e
  USING (department, category)
ORDER BY p.product_id
LIMIT 10;

-- 3. Embedding-backed distillation pattern (`optimization_mode => 'MINIMIZE_COST'`)
--    Exclusive to AI.IF and AI.CLASSIFY with explicit `embeddings => ...`.
--    BigQuery empirically enforces >= 1,600 input rows (~3,000+ recommended for production);
--    using a lookup CTE join (zero inline CASE / `$case_with_value`) plus STRUCT prompt and
--    outer GROUP BY prevents both AST inlining errors and LIMIT pushdown below 1,600 rows.
WITH templates AS (
  SELECT
    0 AS bucket,
    'Outerwear' AS expected_category,
    'Waterproof winter parka zipper broke after rainstorm' AS base_text,
    [0.95, 0.05, 0.05, 0.05, 0.85, 0.10, 0.15, 0.05] AS review_embedding
  UNION ALL
  SELECT
    1,
    'Footwear',
    'Running shoe sole separated during marathon training',
    [0.05, 0.95, 0.05, 0.05, 0.10, 0.85, 0.05, 0.15]
  UNION ALL
  SELECT
    2,
    'Electronics',
    'Bluetooth headphones battery stopped charging',
    [0.05, 0.05, 0.95, 0.05, 0.15, 0.10, 0.85, 0.05]
  UNION ALL
  SELECT
    3,
    'Home',
    'Ceramic pour-over kettle arrived intact and looks great',
    [0.05, 0.05, 0.05, 0.95, 0.05, 0.15, 0.10, 0.85]
),
scaled_reviews AS (
  SELECT
    idx AS review_id,
    t.expected_category,
    CONCAT(t.base_text, ' #', CAST(idx AS STRING)) AS review_text,
    t.review_embedding
  FROM UNNEST(GENERATE_ARRAY(1, 1700)) AS idx
  INNER JOIN templates AS t
    ON MOD(idx, 4) = t.bucket
),
distilled AS (
  SELECT
    review_id,
    expected_category,
    AI.CLASSIFY(
      ('Classify this retail product review into one category:', review_text),
      categories => ['Outerwear', 'Footwear', 'Electronics', 'Home'],
      embeddings => review_embedding,
      optimization_mode => 'MINIMIZE_COST'
    ) AS distilled_category
  FROM scaled_reviews
)
SELECT
  expected_category,
  distilled_category,
  COUNT(*) AS classified_rows
FROM distilled
GROUP BY expected_category, distilled_category
ORDER BY classified_rows DESC
LIMIT 10;
