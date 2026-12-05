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
-- Lesson 04.3 (Solution): Clinical Readmissions TabFM 1.1 vs. Boosted Tree Benchmark
-- Namespace: `solution_` model prefix (isolated from `demo_`)
-- ============================================================================

-- 1. Zero-Shot TabFM 1.1 Evaluation on Healthcare Readmissions (BOOL label -> classification)
WITH train_cohort AS (
  SELECT
    age_band,
    department,
    length_of_stay_days,
    prior_ed_visits_6m,
    comorbidity_index,
    active_medications,
    discharge_followup_scheduled,
    (readmitted_30d = 1) AS is_readmitted
  FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
  WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80
),
eval_cohort AS (
  SELECT
    age_band,
    department,
    length_of_stay_days,
    prior_ed_visits_6m,
    comorbidity_index,
    active_medications,
    discharge_followup_scheduled,
    (readmitted_30d = 1) AS is_readmitted
  FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
  WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
)
SELECT *
FROM AI.EVALUATE(
  (SELECT * FROM train_cohort),
  (SELECT * FROM eval_cohort),
  label_col => 'is_readmitted',
  n_ensembles => 4
);

-- 2. Zero-Shot TabFM 1.1 Predictions on Holdout Clinical Encounters
WITH train_cohort AS (
  SELECT
    age_band,
    department,
    length_of_stay_days,
    prior_ed_visits_6m,
    comorbidity_index,
    active_medications,
    discharge_followup_scheduled,
    (readmitted_30d = 1) AS is_readmitted
  FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
  WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80
),
pred_cohort AS (
  SELECT
    age_band,
    department,
    length_of_stay_days,
    prior_ed_visits_6m,
    comorbidity_index,
    active_medications,
    discharge_followup_scheduled
  FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
  WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
)
SELECT *
FROM AI.PREDICT(
  (SELECT * FROM train_cohort),
  (SELECT * FROM pred_cohort),
  label_col => 'is_readmitted',
  n_ensembles => 4
)
LIMIT 10;

-- 3. Head-to-Head GA BOOSTED_TREE_CLASSIFIER Baseline & Fallback
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_tabfm_health_xgb`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['is_readmitted'],
  max_iterations = 5,
  max_tree_depth = 3,
  learn_rate = 0.15,
  data_split_method = 'NO_SPLIT'
) AS
SELECT
  age_band,
  department,
  length_of_stay_days,
  prior_ed_visits_6m,
  comorbidity_index,
  active_medications,
  discharge_followup_scheduled,
  (readmitted_30d = 1) AS is_readmitted
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80;

-- 4. Evaluate GA Boosted Tree on Exact Same Holdout Split
SELECT
  'BOOSTED_TREE_CLASSIFIER (GA)' AS model_name,
  precision,
  recall,
  accuracy,
  f1_score,
  log_loss,
  roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_tabfm_health_xgb`,
  (
    SELECT
      age_band,
      department,
      length_of_stay_days,
      prior_ed_visits_6m,
      comorbidity_index,
      active_medications,
      discharge_followup_scheduled,
      (readmitted_30d = 1) AS is_readmitted
    FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
    WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) > 80
  )
);
