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
-- Lesson 08.1 Demo: Point-in-Time Features, RLS & TRANSFORM_ONLY Pipelines
-- Vertical: Regulated Banking (`fintech_credit_applications`)
-- ============================================================================

-- 1. Build a timestamped banking feature history table (July pre-app vs. September post-default)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-07-15 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-09-15 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  ROUND(debt_to_income + IF(default_flag = 1, 0.25, 0.01), 3) AS debt_to_income,
  credit_score - IF(default_flag = 1, 110, 0) AS credit_score,
  delinquencies_2y + IF(default_flag = 1, 3, 0) AS delinquencies_2y,
  loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Build loan applications cutoff table (`time` column required by ML.ENTITY_FEATURES_AT_TIME)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP_ADD(
    TIMESTAMP('2026-08-01 00:00:00+00'),
    INTERVAL MOD(ABS(FARM_FINGERPRINT(application_id)), 14) DAY
  ) AS time,
  loan_amount_usd,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 3. Global fixed-timestamp snapshot via ML.FEATURES_AT_TIME (August 15 regulatory cut)
SELECT
  COUNT(*) AS entities_at_cutoff,
  ROUND(AVG(credit_score), 1) AS avg_credit_score,
  ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y,
  MAX(feature_timestamp) AS latest_feature_ts
FROM ML.FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features`,
  time => TIMESTAMP('2026-08-15 00:00:00+00'),
  num_rows => 1,
  ignore_feature_nulls => TRUE
);

-- 4. Per-entity point-in-time training cohort via ML.ENTITY_FEATURES_AT_TIME (zero lookahead)
--    Pass `(entity_id, time)` to ML.ENTITY_FEATURES_AT_TIME and join back to attach labels.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training` AS
SELECT
  pit.*,
  apps.loan_amount_usd,
  apps.default_flag
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features`,
  (SELECT entity_id, time FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications`),
  num_rows => 1,
  ignore_feature_nulls => TRUE
) AS pit
JOIN `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS apps
  ON pit.entity_id = apps.entity_id
  AND pit.feature_timestamp = apps.time;

-- 5. Verify zero lookahead leakage vs. naive latest-snapshot join
WITH naive_latest AS (
  SELECT
    a.entity_id,
    a.default_flag,
    f.delinquencies_2y
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS a
  JOIN `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features` AS f
    ON a.entity_id = f.entity_id
  WHERE f.feature_timestamp = TIMESTAMP('2026-09-15 00:00:00+00')
)
SELECT
  'naive_latest_join_LEAKED' AS join_strategy,
  default_flag,
  ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y
FROM naive_latest
GROUP BY default_flag
UNION ALL
SELECT
  'ML.ENTITY_FEATURES_AT_TIME_CLEAN' AS join_strategy,
  default_flag,
  ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`
GROUP BY default_flag
ORDER BY join_strategy, default_flag;

-- 6. Package reusable SQL preprocessing inside a TRANSFORM_ONLY model
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_feature_transform`
TRANSFORM (
  entity_id,
  ML.STANDARD_SCALER(annual_income_usd) OVER () AS scaled_income,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  ML.QUANTILE_BUCKETIZE(debt_to_income, 4) OVER () AS dti_quartile,
  loan_purpose,
  default_flag
)
OPTIONS (
  model_type = 'TRANSFORM_ONLY'
) AS
SELECT
  entity_id,
  annual_income_usd,
  credit_score,
  debt_to_income,
  loan_purpose,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`;

-- 7. Apply the frozen TRANSFORM_ONLY artifact consistently via ML.TRANSFORM
SELECT
  entity_id,
  ROUND(scaled_income, 3) AS scaled_income,
  ROUND(scaled_credit_score, 3) AS scaled_credit_score,
  dti_quartile,
  loan_purpose,
  default_flag
FROM ML.TRANSFORM(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_feature_transform`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`
)
ORDER BY entity_id
LIMIT 10;
