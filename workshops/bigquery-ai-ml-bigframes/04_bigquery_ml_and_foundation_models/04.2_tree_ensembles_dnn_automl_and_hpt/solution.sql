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
-- Lesson 04.2 (Solution): Clinical Readmission HPT & Cost-Sensitive Thresholding
-- Namespace: `solution_` model prefix (isolated from `demo_`)
-- ============================================================================

-- 1. Train Vizier-Tuned Boosted Tree Classifier on Healthcare Readmissions
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_hpt_clf`
TRANSFORM(
  ML.STANDARD_SCALER(CAST(length_of_stay_days AS FLOAT64)) OVER () AS los_zscore,
  ML.STANDARD_SCALER(CAST(active_medications AS FLOAT64)) OVER () AS meds_zscore,
  ML.FEATURE_CROSS(STRUCT(age_band, department)) AS age_x_dept,
  prior_ed_visits_6m,
  comorbidity_index,
  discharge_followup_scheduled,
  readmitted_30d
)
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

-- 2. Inspect All Vizier HPT Trials via ML.TRIAL_INFO
SELECT
  trial_id,
  is_optimal,
  status,
  hyperparameters,
  hparam_tuning_evaluation_metrics
FROM ML.TRIAL_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_hpt_clf`)
ORDER BY is_optimal DESC, trial_id ASC;

-- 3. Evaluate Optimal Trial on Holdout Encounters (`seq > 80`) at Clinical Recall Threshold `0.30`
SELECT
  precision,
  recall,
  accuracy,
  f1_score,
  log_loss,
  roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_hpt_clf`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
    WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
  ),
  STRUCT(0.30 AS threshold)
);

-- 4. Inspect ROC Curve Operating Points & Clinical Confusion Matrix (`threshold = 0.30`)
SELECT
  ROUND(threshold, 4) AS threshold,
  ROUND(recall, 4) AS recall,
  ROUND(false_positive_rate, 4) AS false_positive_rate,
  true_positives,
  false_positives
FROM ML.ROC_CURVE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_hpt_clf`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
    WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
  )
)
ORDER BY threshold DESC
LIMIT 10;

SELECT *
FROM ML.CONFUSION_MATRIX(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_hpt_clf`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
    WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
  ),
  STRUCT(0.30 AS threshold)
);
