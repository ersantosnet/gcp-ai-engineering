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
-- Lesson 04.1 (Solution): Leakage-Free LINEAR_REG Loan-Sizing Model
-- Namespace: `solution_` model prefix (isolated from `demo_`)
-- ============================================================================

-- 1. Profile Training Cohort Before Fitting
SELECT *
FROM ML.DESCRIBE_DATA(
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      employment_years,
      loan_purpose,
      region,
      loan_amount_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
  ),
  STRUCT(4 AS num_quantiles, 5 AS top_k)
);

-- 2. Train Leakage-Free LINEAR_REG with Inline TRANSFORM and Statistical Inference
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_credit_loan_linear_glm`
TRANSFORM(
  ML.IMPUTER(annual_income_usd, 'median') OVER () AS income_imputed,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.MIN_MAX_SCALER(CAST(employment_years AS FLOAT64)) OVER () AS emp_minmax,
  loan_purpose,
  region,
  loan_amount_usd
)
OPTIONS (
  model_type = 'LINEAR_REG',
  input_label_cols = ['loan_amount_usd'],
  data_split_method = 'NO_SPLIT',
  category_encoding_method = 'DUMMY_ENCODING',
  calculate_p_values = TRUE,
  l1_reg = 0,
  l2_reg = 0,
  max_iterations = 20
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  employment_years,
  loan_purpose,
  region,
  loan_amount_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 3. Inspect Statistical Significance via ML.ADVANCED_WEIGHTS
SELECT
  processed_input,
  weight,
  standard_error,
  p_value
FROM ML.ADVANCED_WEIGHTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_credit_loan_linear_glm`)
ORDER BY p_value ASC NULLS LAST
LIMIT 15;

-- 4. Evaluate Regression Metrics (MAE, MSE, R2) on Held-Out Applicants (`seq > 96`)
SELECT
  mean_absolute_error,
  mean_squared_error,
  SQRT(mean_squared_error) AS rmse_usd,
  r2_score
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_credit_loan_linear_glm`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      employment_years,
      loan_purpose,
      region,
      loan_amount_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
);
