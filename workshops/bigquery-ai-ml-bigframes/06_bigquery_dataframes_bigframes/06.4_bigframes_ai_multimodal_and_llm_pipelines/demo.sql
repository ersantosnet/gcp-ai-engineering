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
-- Lesson 06.4 Demo: Multimodal ObjectRef, DocAI Parse/Chunk & ML.RESIZE_IMAGE
-- Vertical: Telecom Tower Inspection PDFs/PNGs + Churn Telemetry
-- ============================================================================

-- 1. Build a telecom tower ObjectRef catalog (explicit `object_ref` alias; never `AS ref`)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_objects` AS
SELECT
  tower_id,
  asset_type,
  asset_uri,
  inspection_note,
  OBJ.MAKE_REF(asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}') AS object_ref
FROM UNNEST([
  STRUCT(
    'TWR-NE-042' AS tower_id,
    'inspection_pdf' AS asset_type,
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/pdfs/telecom_tower_inspection_042.pdf') AS asset_uri,
    'Sector B 5G panel antenna tilt drift and feeder seal inspection.' AS inspection_note
  ),
  STRUCT(
    'TWR-NE-042',
    'antenna_photo',
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png'),
    'Drone close-up showing bracket misalignment and weatherproofing wear.'
  )
]);

-- 2. Parse telecom inspection PDF with raw-docai and chunk via AI.CHUNK_DOCUMENT
WITH parsed_pdf AS (
  SELECT
    tower_id,
    AI.PARSE_DOCUMENT(
      object_ref,
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      options => JSON '{"schema": "raw-docai"}'
    ) AS parsed_document
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_objects`
  WHERE asset_type = 'inspection_pdf'
)
SELECT
  tower_id,
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 240) AS chunk_excerpt,
  status
FROM AI.CHUNK_DOCUMENT(
  (SELECT tower_id, parsed_document FROM parsed_pdf),
  chunk_size => 500
)
LIMIT 10;

-- 3. Create an Object Table over tower inspection images and resize decoded tensors (224x224)
--    ML.DECODE_IMAGE / ML.RESIZE_IMAGE return unnamed STRUCT<ARRAY<INT64>, ARRAY<FLOAT64>>
--    ([height, width, channels], flattened pixels) and require a BigQuery Enterprise/Enterprise Plus reservation.
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_images_obj`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png']
);

WITH resized AS (
  SELECT
    uri,
    content_type,
    size,
    CAST(
      ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, TRUE)
      AS STRUCT<dims ARRAY<INT64>, pixels ARRAY<FLOAT64>>
    ) AS resized_tensor
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_images_obj`
  LIMIT 5
)
SELECT
  uri,
  content_type,
  size,
  resized_tensor.dims AS tensor_dims,
  ARRAY_LENGTH(resized_tensor.pixels) AS pixel_count
FROM resized;

-- 4. Classify inspection notes and compute text embeddings (canonical active models)
SELECT
  tower_id,
  asset_type,
  AI.CLASSIFY(
    inspection_note,
    categories => ['antenna_tilt', 'weather_seal_wear', 'power_fault', 'normal'],
    endpoint => 'gemini-3.5-flash-lite'
  ) AS predicted_fault_category,
  ARRAY_LENGTH(
    AI.EMBED(inspection_note, endpoint => 'gemini-embedding-2').result
  ) AS embedding_dim
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_objects`;
