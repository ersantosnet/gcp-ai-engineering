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
-- Lesson 02.3 Exercise: Multimodal Visual Filtering & Tensor Preprocessing
-- ============================================================================
-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` over
--         `gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png`.
-- TODO 2: Run single-STRUCT multimodal `AI.IF(('Is this image an aquarium product?', OBJ.GET_ACCESS_URL(pet_images.ref, 'r')))`
--         plus `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(pet_images.data), 128, 128, FALSE)` dimension verification.

SELECT
  claim_obj.claim_id,
  claim_obj.mime_type,
  claim_obj.estimated_repair_usd,
  claim_obj.adjuster_summary
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
WHERE claim_obj.mime_type IN ('image/png', 'application/pdf')
ORDER BY claim_obj.claim_id;
