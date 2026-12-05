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
-- Lesson 06.3 Exercise: Logistic Regression Pipeline Governance & Evaluation
-- ============================================================================

-- TODO 1: After persisting `${PROJECT_ID}.${BQ_DATASET}.solution_06_3_telecom_churn_logreg`
-- from BigFrames `Pipeline.to_gbq(..., replace=True)` in exercise.py, attach governance
-- labels (`('vertical', 'telecom'), ('lesson', '06_3'), ('scope', 'solution')`) via
-- `ALTER MODEL` and evaluate test-set ROC AUC via `ML.EVALUATE`.
SELECT
  IF(subscriber_id <= 'SUB-00080', 'TRAIN', 'TEST') AS split_name,
  COUNT(*) AS rows_count,
  SUM(churned) AS churned_count
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY split_name
ORDER BY split_name;
