-- ============================================================================
-- Sub-Module 01.1: Generative AI Overview, Connections & Remote Models
-- Grounded in NotebookLM: BigQuery Docs — P1 (12841aa1-4b61-4955-9146-ed32fafadf02)
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS `bq_ai_workshop`;

-- Step 1: Mandatory Data Exploration with ML.DESCRIBE_DATA and LIMIT 5
SELECT *
FROM ML.DESCRIBE_DATA(TABLE `bq_ai_workshop.support_tickets`);

SELECT ticket_id, customer_tier, product_area, arr_usd, ticket_text
FROM `bq_ai_workshop.support_tickets`
LIMIT 5;

-- Step 2: Register a Remote Model over Vertex AI Gemini 2.5 Flash using DEFAULT connection
CREATE OR REPLACE MODEL `bq_ai_workshop.gemini_flash_remote`
REMOTE WITH CONNECTION DEFAULT
OPTIONS (
  endpoint = 'gemini-2.5-flash'
);

-- Step 3: Inspect registered model metadata via INFORMATION_SCHEMA / ML metadata
SELECT
  model_name,
  model_type,
  creation_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.MODELS`
WHERE model_name = 'gemini_flash_remote';
