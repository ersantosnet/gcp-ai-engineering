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
-- Lesson 08.1 Exercise: Point-in-Time Features & Reusable TRANSFORM_ONLY Model
-- ============================================================================
-- TODO 1: Build `solution_banking_features_hist` with `(entity_id, feature_timestamp, ...)`
--         across two timestamps per applicant (`2026-07-01` clean baseline, `2026-08-01`
--         sparse NULL update) and `solution_banking_apps` with `(entity_id, time, ...)`
--         (`2026-08-10` application cutoff — `time` is required by ML.ENTITY_FEATURES_AT_TIME).
-- TODO 2: Run `ML.ENTITY_FEATURES_AT_TIME(..., num_rows => 1, ignore_feature_nulls => TRUE)`
--         passing `(SELECT entity_id, time FROM ...)` and join back on `entity_id` and
--         `pit.feature_timestamp = apps.time` to attach `region` and `default_flag` into
--         `solution_banking_pit_training` with zero NULL feature gaps.
-- TODO 3: Create `solution_banking_transform_only` (`model_type = 'TRANSFORM_ONLY'`)
--         with `ML.ROBUST_SCALER(annual_income_usd)` and `ML.STANDARD_SCALER(debt_to_income)`.

SELECT
  application_id AS entity_id,
  annual_income_usd,
  debt_to_income,
  credit_score,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
ORDER BY application_id
LIMIT 10;
