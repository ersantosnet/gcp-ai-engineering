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
-- Lesson 02.3 Solution: Multimodal Visual Filtering & Tensor Preprocessing
-- Uses `solution_` prefixed Object Table to avoid concurrent collisions.
-- ============================================================================

CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
);

-- 1. Single-STRUCT multimodal AI.IF + AI.GENERATE structured classification
WITH classified_images AS (
  SELECT
    pet_images.uri,
    AI.IF(
      (
        'Does this image depict an aquarium tank, filter, pump, or aquatic accessory?',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash'
    ) AS is_aquarium_product,
    AI.GENERATE(
      (
        'Classify this product image into a concise category and 1-sentence visual caption:',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'product_category STRING, visual_caption STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 96}}'
    ) AS caption_struct
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  is_aquarium_product,
  caption_struct.product_category,
  caption_struct.visual_caption,
  caption_struct.status
FROM classified_images;

-- 2. Verify 128x128 RGB tensor preprocessing directly over Object Table bytes
--    Returns STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64>>
--    (Requires BigQuery Enterprise or Enterprise Plus edition reservation.)
WITH resized AS (
  SELECT
    pet_images.uri,
    ML.RESIZE_IMAGE(ML.DECODE_IMAGE(pet_images.data), 128, 128, FALSE) AS rgb_128_img
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  rgb_128_img.dimensions[OFFSET(0)] AS height_px,
  rgb_128_img.dimensions[OFFSET(1)] AS width_px,
  rgb_128_img.dimensions[OFFSET(2)] AS channels,
  ARRAY_LENGTH(rgb_128_img.values) AS total_pixel_values
FROM resized;
