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
-- Lesson 08.3 Demo: Skew, Drift, TFDV & Vector/AI Index Health Monitoring
-- Vertical: Regulated Banking (`fintech_credit_applications`)
-- ============================================================================

-- 1. Materialize a baseline serving window matching training distributions
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline` AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Materialize a macro-shifted serving window (higher DTI, shifted loan_purpose, lower scores)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted` AS
SELECT
  ROUND(annual_income_usd * 0.82, 2) AS annual_income_usd,
  ROUND(debt_to_income + 0.24, 3) AS debt_to_income,
  credit_score - 65 AS credit_score,
  delinquencies_2y + 1 AS delinquencies_2y,
  IF(MOD(ABS(FARM_FINGERPRINT(application_id)), 10) < 7, 'debt_consolidation', loan_purpose) AS loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 3. Train a baseline credit classifier whose training statistics anchor ML.VALIDATE_DATA_SKEW
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_monitor_model`
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 10
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`;

-- 4. Detect training-serving skew via ML.VALIDATE_DATA_SKEW (JSD for numeric, L-inf for categorical)
SELECT
  input,
  metric,
  threshold,
  ROUND(value, 4) AS divergence_value,
  is_anomaly
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_monitor_model`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
)
ORDER BY divergence_value DESC;

-- 5. Detect serving-to-serving temporal drift via ML.VALIDATE_DATA_DRIFT
SELECT
  input,
  metric,
  threshold,
  ROUND(value, 4) AS divergence_value,
  is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  (
    SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`
  ),
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
)
ORDER BY divergence_value DESC;

-- 6. Compute TensorFlow Data Validation (TFDV) profiles and validate baseline vs. shifted stats
WITH base_stats AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(
    (
      SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
      FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`
    )
  )
),
shifted_stats AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`)
)
SELECT
  ML.TFDV_VALIDATE(
    base_stats.dataset_feature_statistics_list,
    shifted_stats.dataset_feature_statistics_list
  ) AS tfdv_validation_anomalies
FROM base_stats
CROSS JOIN shifted_stats;

-- 7. Monitor Vector Index coverage_percentage health via INFORMATION_SCHEMA
SELECT
  table_name,
  index_name,
  index_status,
  coverage_percentage,
  last_refresh_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
ORDER BY coverage_percentage ASC;
