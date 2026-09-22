-- ============================================================================
-- Sub-Module 01.4: Multimodal Object Tables & Cloud Run Remote Functions
-- ============================================================================

-- 1. Create a BigLake Object Table over public sample product images on GCS
CREATE OR REPLACE EXTERNAL TABLE `bq_ai_workshop.cymbal_product_images`
WITH CONNECTION `DEFAULT`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
);

-- 2. Inspect Object Table metadata
SELECT uri, content_type, size, updated
FROM `bq_ai_workshop.cymbal_product_images`
LIMIT 5;

-- 3. Run Multimodal AI.GENERATE over the GCS images to extract structured catalog attributes
SELECT
  uri,
  AI.GENERATE(
    ('Identify the pet product in this image, its dominant color, and target animal.', OBJ.GET_ACCESS_URL(ref, 'r')),
    connection_id => 'DEFAULT',
    endpoint => 'gemini-2.5-flash',
    output_schema => 'product_title STRING, animal_type STRING, dominant_color STRING'
  ) AS visual_attributes
FROM `bq_ai_workshop.cymbal_product_images` AS ref
LIMIT 5;

-- 4. Define a Cloud Run Remote Function signature in SQL
CREATE OR REPLACE FUNCTION `bq_ai_workshop.translate_ticket_text`(text_input STRING, target_lang STRING)
RETURNS STRING
REMOTE WITH CONNECTION `DEFAULT`
OPTIONS (
  endpoint = 'https://bq-translate-service-uc.a.run.app',
  max_batching_rows = 50
);
