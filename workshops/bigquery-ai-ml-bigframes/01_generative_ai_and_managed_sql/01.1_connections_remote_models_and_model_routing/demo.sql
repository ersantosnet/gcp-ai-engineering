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
-- Lesson 01.1 Demo: Connections, Remote Models & Canonical Model Routing
-- Vertical: Retail & Global E-Commerce (`v_ecommerce_products`, `support_tickets`)
-- ============================================================================

-- 1. Explore the retail catalog view (billed to caller `${PROJECT_ID}`, never public project)
SELECT
  product_id,
  brand,
  category,
  department,
  retail_price,
  rich_description
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price >= 40.0
ORDER BY retail_price DESC
LIMIT 5;

-- 2. Register an explicit Cloud Resource Connection remote model (balanced tier: gemini-3.8-flash)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_flash_remote`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
);

-- 3. Register a high-throughput remote model tier (fast triage: gemini-3.5-flash-lite)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_lite_remote`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.5-flash-lite'
);

-- 4. Audit backing retail dataset tables/views via INFORMATION_SCHEMA.TABLES
--    NOTE: BigQuery exposes registered remote models via the Models REST API
--    (`bigquery.Client.list_models(dataset_id)` or `bq ls --models`), not an INFORMATION_SCHEMA view.
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN ('v_ecommerce_products', 'retail_multilingual_reviews', 'support_tickets')
ORDER BY table_name;

-- 5. Compare implicit default connection (omit `connection_id`; NEVER pass `'DEFAULT'`)
--    against explicit Cloud Resource Connection routing on retail products
SELECT
  product_id,
  brand,
  AI.GENERATE(
    CONCAT('Write a concise 8-word storefront tagline for: ', rich_description),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.2, "max_output_tokens": 48}}'
  ).result AS default_conn_tagline,
  AI.GENERATE(
    CONCAT('Assign one 2-word merchandising theme for: ', rich_description),
    connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
    endpoint => 'gemini-3.5-flash-lite',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 32}}'
  ).result AS explicit_conn_theme
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price >= 40.0
LIMIT 5;

-- Reference DDL templates for Vertex AI Open, Tuned, and Custom HTTPS endpoints
-- (Uncomment after deploying a target Vertex AI Endpoint in your project):
-- CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_tuned_retail_model`
-- REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
-- OPTIONS (
--   endpoint = 'https://us-central1-aiplatform.googleapis.com/v1/projects/${PROJECT_ID}/locations/us-central1/endpoints/YOUR_TUNED_ENDPOINT_ID'
-- );
