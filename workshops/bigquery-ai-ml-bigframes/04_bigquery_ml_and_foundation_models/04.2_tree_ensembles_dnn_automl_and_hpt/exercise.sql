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
-- Lesson 04.2 (Exercise): Clinical Readmission HPT & Cost-Sensitive Thresholding
-- Objective:
--   1. Train `exercise_readmission_hpt_clf` (`BOOSTED_TREE_CLASSIFIER`) on
--      `healthcare_readmissions` (`seq <= 80`) with inline `TRANSFORM(...)`
--      including `ML.FEATURE_CROSS(STRUCT(age_band, department))` and Vizier HPT
--      (`num_trials = 2`, `hparam_tuning_objectives = ['ROC_AUC']`,
--      `learn_rate = HPARAM_RANGE(0.05, 0.25)`, `max_tree_depth = HPARAM_CANDIDATES([3, 5])`).
--   2. Audit all trials using `ML.TRIAL_INFO`.
--   3. Evaluate on holdout `seq > 80` with `ML.EVALUATE`, `ML.ROC_CURVE`, and
--      `ML.CONFUSION_MATRIX(..., STRUCT(0.30 AS threshold))`.
-- ============================================================================

-- Starter Cohort Check: Verify class balance across training and holdout encounters
SELECT
  IF(CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80, 'TRAIN', 'TEST') AS split_name,
  COUNT(*) AS encounter_count,
  SUM(readmitted_30d) AS readmissions,
  ROUND(AVG(readmitted_30d), 3) AS readmission_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
GROUP BY split_name
ORDER BY split_name;

-- TODO: Add CREATE OR REPLACE MODEL with TRANSFORM + Vizier HPT (`NUM_TRIALS = 2`),
-- ML.TRIAL_INFO, ML.ROC_CURVE, and ML.CONFUSION_MATRIX at threshold 0.30.
