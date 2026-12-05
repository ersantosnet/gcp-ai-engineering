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
-- Lesson 04.3 (Exercise): Clinical Readmissions TabFM 1.1 vs. Boosted Tree Benchmark
-- Objective:
--   1. Split `healthcare_readmissions` into TRAIN (`seq <= 80`) and TEST (`seq > 80`),
--      casting `readmitted_30d = 1` to BOOL `is_readmitted` so TabFM 1.1 performs
--      classification (NOT regression).
--   2. Evaluate zero-shot TabFM 1.1 via `AI.EVALUATE(..., label_col => 'is_readmitted', n_ensembles => 4)`
--      and score sample holdout encounters via `AI.PREDICT`.
--   3. Train a GA `BOOSTED_TREE_CLASSIFIER` (`exercise_tabfm_health_xgb`) on the exact
--      same split and compare holdout `roc_auc` and `f1_score`.
-- ============================================================================

-- Starter Verification: Confirm Healthcare cohort sits cleanly inside TabFM 1.1 limits
SELECT
  COUNT(*) AS total_rows,
  COUNTIF(CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80) AS train_rows,
  COUNTIF(CAST(SUBSTR(encounter_id, 5) AS INT64) > 80) AS eval_rows,
  COUNT(DISTINCT readmitted_30d) AS num_classes
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`;

-- TODO: Add AI.EVALUATE + AI.PREDICT (label_col => 'is_readmitted', n_ensembles => 4)
-- and head-to-head GA BOOSTED_TREE_CLASSIFIER benchmark.
