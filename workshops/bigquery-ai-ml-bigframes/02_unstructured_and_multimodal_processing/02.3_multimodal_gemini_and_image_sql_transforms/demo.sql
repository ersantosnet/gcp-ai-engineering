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
-- Lesson 02.3 Demo: Multimodal Gemini & Native SQL Image Tensor Transforms
-- Vertical: Insurance Claims & Media (`insurance_claims_objects`, `cymbal-pets`)
-- ============================================================================

-- 1. Create a BigLake Object Table over Tier 2 public Cymbal Pets PNG images
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
);

-- 2. Multimodal AI.GENERATE over ObjectRefRuntime (`OBJ.GET_ACCESS_URL(pet_images.ref, 'r')`)
--    Notice explicit alias `AS pet_images` (NEVER `AS ref`).
WITH vision_attrs AS (
  SELECT
    pet_images.uri,
    AI.GENERATE(
      (
        'Identify this pet product, its dominant color, and target animal category:',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'product_title STRING, target_animal STRING, dominant_color STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 128}}'
    ) AS attrs
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  attrs.product_title,
  attrs.target_animal,
  attrs.dominant_color,
  attrs.status
FROM vision_attrs;

-- 3. Joint multimodal insurance inspection: combine structured repair reserve + damage photo
WITH claim_triage AS (
  SELECT
    claim_obj.claim_id,
    claim_obj.policy_id,
    claim_obj.estimated_repair_usd,
    AI.GENERATE(
      (
        CONCAT(
          'Inspect this insurance asset alongside the adjuster note ("',
          claim_obj.adjuster_summary,
          '") and estimated repair reserve USD ',
          CAST(claim_obj.estimated_repair_usd AS STRING),
          '. Return concise structured triage fields:'
        ),
        OBJ.GET_ACCESS_URL(claim_obj.object_ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'visual_summary STRING, severity_tier STRING, requires_field_adjuster BOOL',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 512}}'
    ) AS triage
  FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
  WHERE claim_obj.mime_type = 'image/png'
  LIMIT 3
)
SELECT
  claim_id,
  policy_id,
  estimated_repair_usd,
  triage.visual_summary,
  triage.severity_tier,
  triage.requires_field_adjuster,
  triage.status
FROM claim_triage;

-- 4. Native BigQuery SQL image tensor transforms (decode -> resize 64x64 -> HSV -> convert type)
--    ML.CONVERT_IMAGE_TYPE accepts exactly 1 argument (toggling FLOAT64 [0,1] <-> INT64 [0,255])
--    and returns STRUCT<dimensions ARRAY<INT64>, values ARRAY<INT64|FLOAT64>>;
--    requires BigQuery Enterprise or Enterprise Plus edition reservation.
WITH transformed AS (
  SELECT
    pet_images.uri,
    ML.CONVERT_IMAGE_TYPE(
      ML.CONVERT_COLOR_SPACE(
        ML.RESIZE_IMAGE(
          ML.DECODE_IMAGE(pet_images.data),
          64,
          64,
          FALSE
        ),
        'HSV'
      )
    ) AS hsv_converted_img
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  hsv_converted_img.dimensions[OFFSET(0)] AS height_px,
  hsv_converted_img.dimensions[OFFSET(1)] AS width_px,
  hsv_converted_img.dimensions[OFFSET(2)] AS channels,
  ARRAY_LENGTH(hsv_converted_img.values) AS total_pixel_values
FROM transformed;

-- 5. Deterministic Cloud Vision labeling via CLOUD_AI_VISION_V1 remote model + ML.ANNOTATE_IMAGE
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_vision_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_VISION_V1'
);

SELECT
  uri,
  JSON_VALUE(ml_annotate_image_result, '$.label_annotations[0].description') AS top_vision_label,
  SAFE_CAST(JSON_VALUE(ml_annotate_image_result, '$.label_annotations[0].score') AS FLOAT64) AS top_label_score,
  ml_annotate_image_status
FROM ML.ANNOTATE_IMAGE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_vision_model`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images`
    ORDER BY uri
    LIMIT 3
  ),
  STRUCT(['LABEL_DETECTION'] AS vision_features)
);
