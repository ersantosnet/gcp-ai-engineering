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
-- Lesson 04.4 (Exercise): Healthcare Segment Attribution & Intervention Causal Impact
-- Objective:
--   1. Run `AI.KEY_DRIVERS` on `healthcare_readmissions` using `interest_label_col`
--      over `dimension_cols => ['age_band', 'department']`.
--   2. Train a persisted `CONTRIBUTION_ANALYSIS` `sum_ratio` model
--      (`SUM(readmitted_30d)/SUM(encounter_unit)`) and inspect `ML.GET_INSIGHTS`.
--   3. Measure the causal impact of a post-discharge nurse-call intervention launched
--      on `TIMESTAMP '2026-03-01 00:00:00+00'` using `AI.CAUSAL_EFFECT`
--      with `intervention_timestamp => TIMESTAMP '...'`.
-- ============================================================================

-- Starter Verification: Compare Early vs. Late Cohort Readmission Volume by Department
SELECT
  department,
  (CAST(SUBSTR(encounter_id, 5) AS INT64) > 50) AS is_interest_period,
  COUNT(*) AS encounters,
  SUM(readmitted_30d) AS readmissions,
  ROUND(AVG(readmitted_30d), 3) AS readmission_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
GROUP BY department, is_interest_period
ORDER BY department, is_interest_period;

-- TODO: Implement AI.KEY_DRIVERS (interest_label_col), CONTRIBUTION_ANALYSIS sum_ratio +
-- ML.GET_INSIGHTS, and AI.CAUSAL_EFFECT (intervention_timestamp).
