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
-- Lesson 04.1 (Exercise): Leakage-Free LINEAR_REG Loan-Sizing Model
-- Objective:
--   1. Profile `fintech_credit_applications` training rows (`seq <= 96`) with
--      `ML.DESCRIBE_DATA`.
--   2. Train `exercise_credit_loan_linear_glm` (`model_type = 'LINEAR_REG'`)
--      predicting `loan_amount_usd` using an inline `TRANSFORM(...)` clause with
--      `ML.ROBUST_SCALER`, `ML.STANDARD_SCALER`, `ML.IMPUTER`, and
--      `calculate_p_values = TRUE` (`category_encoding_method = 'DUMMY_ENCODING'`,
--      `l1_reg = 0`, `l2_reg = 0`).
--   3. Inspect `ML.ADVANCED_WEIGHTS` and evaluate RMSE / R2 on holdout `seq > 96`.
-- ============================================================================

-- Step 1: Profile the training cohort before modeling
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

-- Step 2 (TODO): Replace this preview query with `CREATE OR REPLACE MODEL`
-- using `TRANSFORM(...)` (`ML.ROBUST_SCALER`, `ML.STANDARD_SCALER`, `ML.IMPUTER`)
-- and `OPTIONS(model_type = 'LINEAR_REG', input_label_cols = ['loan_amount_usd'], ...)`
-- followed by `ML.ADVANCED_WEIGHTS` and `ML.EVALUATE` on `seq > 96`.
SELECT
  application_id,
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
LIMIT 5;
