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
-- Lesson 08.3 Solution: Skew, Drift, TFDV Validation & Fail-Closed Index Health
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Build a shifted serving snapshot stressing both numerical (DTI) and categorical (region) features
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window` AS
SELECT
  annual_income_usd,
  ROUND(debt_to_income + 0.28, 3) AS debt_to_income,
  credit_score - 55 AS credit_score,
  delinquencies_2y,
  loan_purpose,
  IF(MOD(ABS(FARM_FINGERPRINT(application_id)), 4) < 3, 'west', region) AS region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Detect serving-to-serving drift under tightened 0.15 regulated banking thresholds
SELECT
  input,
  metric,
  threshold,
  ROUND(value, 4) AS divergence_value,
  is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  (
    SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  ),
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY divergence_value DESC;

-- 3. Generate and validate TFDV profiles between baseline and shifted serving tables
WITH base_tfdv AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(
    (
      SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
      FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    )
  )
),
shifted_tfdv AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window`)
)
SELECT
  ML.TFDV_VALIDATE(
    base_tfdv.dataset_feature_statistics_list,
    shifted_tfdv.dataset_feature_statistics_list
  ) AS tfdv_anomalies
FROM base_tfdv
CROSS JOIN shifted_tfdv;

-- 4. Fail-closed metadata verification over INFORMATION_SCHEMA.TABLES + VECTOR_INDEXES
SELECT
  t.table_name,
  t.table_type,
  v.index_name,
  v.coverage_percentage
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES` AS v
  ON t.table_name = v.table_name
WHERE t.table_name IN ('fintech_credit_applications', 'solution_banking_drift_window')
ORDER BY t.table_name;
