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
-- Lesson 04.4 (Solution): Healthcare Segment Attribution & Intervention Causal Impact
-- Namespace: `solution_` model/table prefixes (isolated from `demo_`)
-- ============================================================================

-- 1. Zero-DDL Segment Driver Analysis via AI.KEY_DRIVERS (`interest_label_col`)
WITH readmission_segments AS (
  SELECT
    age_band,
    department,
    CAST(length_of_stay_days AS FLOAT64) AS stay_days,
    (CAST(SUBSTR(encounter_id, 5) AS INT64) > 50) AS is_interest_period
  FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
)
SELECT *
FROM AI.KEY_DRIVERS(
  (SELECT * FROM readmission_segments),
  metric_col => 'stay_days',
  dimension_cols => ['age_band', 'department'],
  interest_label_col => 'is_interest_period',
  top_k => 10
);

-- 2. Persisted GA Contribution Analysis (`sum_ratio`: Readmission Rate = SUM(readmitted)/SUM(unit))
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_rate_contrib`
OPTIONS (
  model_type = 'CONTRIBUTION_ANALYSIS',
  contribution_metric = 'SUM(readmitted_float)/SUM(encounter_unit)',
  dimension_id_cols = ['age_band', 'department'],
  is_test_col = 'is_test_period',
  min_apriori_support = 0.05
) AS
SELECT
  age_band,
  department,
  CAST(readmitted_30d AS FLOAT64) AS readmitted_float,
  1.0 AS encounter_unit,
  (CAST(SUBSTR(encounter_id, 5) AS INT64) > 50) AS is_test_period
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`;

SELECT
  contributors,
  metric_test,
  metric_control,
  metric_test_over_metric_control,
  metric_test_over_complement,
  metric_control_over_complement
FROM ML.GET_INSIGHTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_readmission_rate_contrib`)
ORDER BY ABS(metric_test - metric_control) DESC
LIMIT 10;

-- 3. Counterfactual Impact of Post-Discharge Nurse Call Intervention via AI.CAUSAL_EFFECT
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_nurse_call_daily` AS
SELECT
  TIMESTAMP_ADD(TIMESTAMP '2026-01-01 00:00:00+00', INTERVAL day_idx DAY) AS event_ts,
  ROUND(
    42.0
    + 4.5 * SIN(2.0 * ACOS(-1) * MOD(day_idx, 7) / 7.0)
    - IF(day_idx >= 59, 9.5, 0.0)
    + MOD(day_idx * 13, 5) * 0.4,
    2
  ) AS daily_readmissions
FROM UNNEST(GENERATE_ARRAY(0, 89)) AS day_idx;

SELECT *
FROM AI.CAUSAL_EFFECT(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_nurse_call_daily`,
  data_col => 'daily_readmissions',
  timestamp_col => 'event_ts',
  intervention_timestamp => TIMESTAMP '2026-03-01 00:00:00+00',
  confidence_level => 0.95,
  output_time_series => TRUE
)
LIMIT 15;
