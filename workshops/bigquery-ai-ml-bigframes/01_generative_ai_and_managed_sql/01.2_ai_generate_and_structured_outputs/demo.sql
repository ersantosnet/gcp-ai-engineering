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
-- Lesson 01.2 Demo: AI.GENERATE, Typed Scalars & Structured Table Outputs
-- Vertical: Retail & Global E-Commerce (`v_ecommerce_products`)
-- ============================================================================

-- 1. Scalar AI.GENERATE with constrained output_schema (returns typed STRUCT fields + status)
WITH enriched_catalog AS (
  SELECT
    product_id,
    brand,
    category,
    retail_price,
    AI.GENERATE(
      CONCAT(
        'Extract merchandising attributes for this retail item: ',
        rich_description
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'primary_material STRING, target_season STRING, has_eco_claim BOOL, quality_tier STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'
    ) AS enriched
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
  WHERE retail_price >= 30.0
  LIMIT 5
)
SELECT
  product_id,
  brand,
  category,
  retail_price,
  enriched.primary_material,
  enriched.target_season,
  enriched.has_eco_claim,
  enriched.quality_tier,
  enriched.status
FROM enriched_catalog;

-- 2. Typed Scalar Functions: AI.GENERATE_BOOL, AI.GENERATE_INT, AI.GENERATE_DOUBLE
SELECT
  review_id,
  category,
  star_rating,
  AI.GENERATE_BOOL(
    CONCAT('Does this customer review mention a hardware or quality defect? ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS mentions_defect,
  AI.GENERATE_INT(
    CONCAT('Assign an operational urgency integer from 1 (low) to 5 (critical): ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS urgency_1_to_5,
  AI.GENERATE_DOUBLE(
    CONCAT('Estimate return probability between 0.0 and 1.0 for this review: ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS return_probability
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
LIMIT 6;

-- 3. Register a remote model for TVF structured table & text generation
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_table_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
);

-- 4. Table-Valued AI.GENERATE_TABLE (expands output_schema into top-level SQL columns)
SELECT
  product_id,
  brand,
  seo_headline,
  target_audience,
  suggested_margin_band,
  status
FROM AI.GENERATE_TABLE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_table_model`,
  (
    SELECT
      product_id,
      brand,
      CONCAT('Produce merchandising metadata for: ', rich_description) AS prompt
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
    WHERE retail_price >= 50.0
    LIMIT 5
  ),
  STRUCT(
    'seo_headline STRING, target_audience STRING, suggested_margin_band STRING' AS output_schema,
    0.1 AS temperature,
    160 AS max_output_tokens
  )
);

-- 5. Table-Valued AI.GENERATE_TEXT over the governed remote model
SELECT
  product_id,
  brand,
  result AS short_copy,
  status
FROM AI.GENERATE_TEXT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_table_model`,
  (
    SELECT
      product_id,
      brand,
      CONCAT('Write a 12-word e-commerce catalog blurb for: ', rich_description) AS prompt
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
    WHERE retail_price >= 50.0
    LIMIT 3
  ),
  STRUCT(
    0.2 AS temperature,
    64 AS max_output_tokens
  )
);
