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
-- Lesson 04.3 (Demo): Zero-Shot TabFM 1.1 vs. Classical Boosted Tree Benchmark
-- Vertical: FinTech Credit Underwriting (`fintech_credit_applications`)
-- Caps: 8 features (<=128), 96 train rows (<=80,000), 2 classes (<=10), n_ensembles=4 (1..32)
-- Critical Typing Rule: STRING/BOOL `label_col` -> classification; INT64/FLOAT64 -> regression
-- ============================================================================

-- 1. Zero-Shot TabFM 1.1 Classification Predictions via AI.PREDICT (Preview)
WITH train_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
),
pred_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
)
SELECT *
FROM AI.PREDICT(
  (SELECT * FROM train_cohort),
  (SELECT * FROM pred_cohort),
  label_col => 'default_label',
  n_ensembles => 4
)
LIMIT 10;

-- 2. Zero-Shot TabFM 1.1 Holdout Evaluation via AI.EVALUATE (Preview)
WITH train_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
),
eval_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
)
SELECT *
FROM AI.EVALUATE(
  (SELECT * FROM train_cohort),
  (SELECT * FROM eval_cohort),
  label_col => 'default_label',
  n_ensembles => 4
);

-- 3. Head-to-Head GA Classical Baseline & Fallback: BOOSTED_TREE_CLASSIFIER on Exact Same Split
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_tabfm_bench_xgb`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  loan_amount_usd,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_label
)
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_label'],
  max_iterations = 5,
  max_tree_depth = 3,
  learn_rate = 0.15,
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  IF(default_flag = 1, 'default', 'repaid') AS default_label
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 4. Evaluate GA Boosted Tree Champion on Identical Holdout Cohort
SELECT
  'BOOSTED_TREE_CLASSIFIER (GA)' AS model_name,
  precision,
  recall,
  accuracy,
  f1_score,
  log_loss,
  roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_tabfm_bench_xgb`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      loan_amount_usd,
      delinquencies_2y,
      employment_years,
      loan_purpose,
      region,
      IF(default_flag = 1, 'default', 'repaid') AS default_label
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
);
