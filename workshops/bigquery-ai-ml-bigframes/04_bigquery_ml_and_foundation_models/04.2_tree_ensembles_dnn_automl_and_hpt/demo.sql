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
-- Lesson 04.2 (Demo): Tree Ensembles, DNN, Wide-and-Deep, AutoML & Vizier HPT
-- Verticals: FinTech Credit (`fintech_credit_applications`) & Healthcare (`healthcare_readmissions`)
-- Namespace: `demo_` model prefixes (isolated from `solution_`)
-- ============================================================================

-- 1. Boosted Tree Classifier (XGBoost Backend) with Inline TRANSFORM & Feature Crosses
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_boosted_tree`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  ML.FEATURE_CROSS(STRUCT(region, loan_purpose)) AS region_x_purpose,
  ML.POLYNOMIAL_EXPAND(
    STRUCT(debt_to_income, CAST(credit_score AS FLOAT64) AS score_f),
    2
  ) AS dti_score_poly,
  delinquencies_2y,
  employment_years,
  loan_amount_usd,
  default_flag
)
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_flag'],
  booster_type = 'GBTREE',
  max_iterations = 5,
  max_tree_depth = 3,
  learn_rate = 0.15,
  subsample = 0.85,
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  debt_to_income,
  credit_score,
  annual_income_usd,
  region,
  loan_purpose,
  delinquencies_2y,
  employment_years,
  loan_amount_usd,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 2. Random Forest Classifier (Bagged Tree Ensemble Baseline)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_random_forest`
OPTIONS (
  model_type = 'RANDOM_FOREST_CLASSIFIER',
  input_label_cols = ['default_flag'],
  num_parallel_tree = 5,
  max_tree_depth = 3,
  subsample = 0.8,
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  debt_to_income,
  credit_score,
  annual_income_usd,
  region,
  loan_purpose,
  delinquencies_2y,
  employment_years,
  loan_amount_usd,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 3. Deep Neural Network (`DNN_CLASSIFIER`) — Validated via Dry-Run in Fast Smoke Runs
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_dnn_clf`
OPTIONS (
  model_type = 'DNN_CLASSIFIER',
  input_label_cols = ['default_flag'],
  hidden_units = [32, 16],
  activation_fn = 'RELU',
  dropout = 0.1,
  batch_size = 32,
  max_iterations = 10,
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  debt_to_income,
  credit_score,
  annual_income_usd,
  region,
  loan_purpose,
  delinquencies_2y,
  employment_years,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 4. Wide-and-Deep Classifier (`DNN_LINEAR_COMBINED_CLASSIFIER`) — Dry-Run Validated
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_wide_and_deep`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.FEATURE_CROSS(STRUCT(region, loan_purpose)) AS region_x_purpose,
  delinquencies_2y,
  default_flag
)
OPTIONS (
  model_type = 'DNN_LINEAR_COMBINED_CLASSIFIER',
  input_label_cols = ['default_flag'],
  hidden_units = [32, 16],
  activation_fn = 'RELU',
  dropout = 0.1,
  batch_size = 32,
  max_iterations = 10,
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  debt_to_income,
  credit_score,
  region,
  loan_purpose,
  delinquencies_2y,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 5. AutoML Tables Classifier (`AUTOML_CLASSIFIER`) — Dry-Run Validated (1.0h Min Budget)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_automl_clf`
OPTIONS (
  model_type = 'AUTOML_CLASSIFIER',
  input_label_cols = ['default_flag'],
  budget_hours = 1.0,
  optimization_objective = 'MAXIMIZE_AU_ROC'
) AS
SELECT
  debt_to_income,
  credit_score,
  annual_income_usd,
  region,
  loan_purpose,
  delinquencies_2y,
  employment_years,
  loan_amount_usd,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 6. Managed Vizier Hyperparameter Tuning (`NUM_TRIALS = 2`) on Clinical Readmissions
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_readmission_xgb_hpt`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['readmitted_30d'],
  num_trials = 2,
  max_parallel_trials = 2,
  hparam_tuning_objectives = ['ROC_AUC'],
  learn_rate = HPARAM_RANGE(0.05, 0.25),
  max_tree_depth = HPARAM_CANDIDATES([3, 5]),
  max_iterations = 5,
  data_split_method = 'RANDOM',
  data_split_eval_fraction = 0.2,
  data_split_test_fraction = 0.15
) AS
SELECT
  age_band,
  department,
  length_of_stay_days,
  prior_ed_visits_6m,
  comorbidity_index,
  active_medications,
  discharge_followup_scheduled,
  readmitted_30d
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80;

-- 7. Audit Vizier HPT Trials via ML.TRIAL_INFO
SELECT
  trial_id,
  is_optimal,
  status,
  hyperparameters,
  hparam_tuning_evaluation_metrics
FROM ML.TRIAL_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_readmission_xgb_hpt`)
ORDER BY is_optimal DESC, trial_id ASC;

-- 8. Tree Split-Gain Feature Importance on FinTech Boosted Tree
SELECT
  feature,
  importance_weight,
  ROUND(importance_gain, 4) AS importance_gain,
  ROUND(importance_cover, 4) AS importance_cover
FROM ML.FEATURE_IMPORTANCE(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_boosted_tree`)
ORDER BY importance_gain DESC
LIMIT 10;

-- 9. Head-to-Head Holdout Evaluation (`ML.EVALUATE`), ROC Sweep (`ML.ROC_CURVE`),
--    and Cost-Sensitive Confusion Matrix (`ML.CONFUSION_MATRIX`)
SELECT 'boosted_tree' AS model_family, precision, recall, accuracy, f1_score, log_loss, roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_boosted_tree`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
)
UNION ALL
SELECT 'random_forest' AS model_family, precision, recall, accuracy, f1_score, log_loss, roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_random_forest`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
);

SELECT
  ROUND(threshold, 4) AS threshold,
  ROUND(recall, 4) AS recall,
  ROUND(false_positive_rate, 4) AS false_positive_rate,
  true_positives,
  false_positives,
  true_negatives,
  false_negatives
FROM ML.ROC_CURVE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_boosted_tree`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
)
ORDER BY threshold DESC
LIMIT 10;

SELECT *
FROM ML.CONFUSION_MATRIX(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_boosted_tree`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  ),
  STRUCT(0.25 AS threshold)
);
