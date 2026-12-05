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
-- Lesson 08.1 Solution: Point-in-Time Features & Reusable TRANSFORM_ONLY Model
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Build sparse timestamped feature history (July complete + August partial update + Oct future)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_features_hist` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-07-01 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-08-01 00:00:00+00') AS feature_timestamp,
  CAST(NULL AS FLOAT64) AS annual_income_usd,
  debt_to_income,
  credit_score,
  CAST(NULL AS INT64) AS delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-10-01 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  ROUND(debt_to_income + 0.30, 3) AS debt_to_income,
  credit_score - 95 AS credit_score,
  delinquencies_2y + 4 AS delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Build application cutoff table (`time` column required by ML.ENTITY_FEATURES_AT_TIME)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-08-10 00:00:00+00') AS time,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 3. Assemble point-in-time cohort backfilling sparse August NULLs from July (excluding October)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training` AS
SELECT
  pit.*,
  apps.region,
  apps.default_flag
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_features_hist`,
  (SELECT entity_id, time FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps`),
  num_rows => 1,
  ignore_feature_nulls => TRUE
) AS pit
JOIN `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps` AS apps
  ON pit.entity_id = apps.entity_id
  AND pit.feature_timestamp = apps.time;

-- 4. Create reusable TRANSFORM_ONLY model with robust income scaling
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_transform_only`
TRANSFORM (
  entity_id,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS robust_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  credit_score,
  delinquencies_2y,
  region,
  default_flag
)
OPTIONS (
  model_type = 'TRANSFORM_ONLY'
) AS
SELECT
  entity_id,
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training`;

-- 5. Verify zero NULL backfills and transformed outputs
SELECT
  COUNT(*) AS row_count,
  COUNTIF(robust_income IS NULL) AS null_income_rows,
  ROUND(AVG(scaled_dti), 4) AS avg_scaled_dti,
  MAX(delinquencies_2y) AS max_delinquencies_at_cutoff
FROM ML.TRANSFORM(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_transform_only`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training`
);
