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
-- Lesson 04.4 (Demo): XAI, AI.KEY_DRIVERS, CONTRIBUTION_ANALYSIS & AI.CAUSAL_EFFECT
-- Empirically Verified Parameter Locks:
--   * AI.KEY_DRIVERS   -> `interest_label_col => '...'`
--   * AI.CAUSAL_EFFECT -> `intervention_timestamp => TIMESTAMP '...'`
-- Namespace: `demo_` model/table prefixes (isolated from `solution_`)
-- ============================================================================

-- 1. Train Standalone Explainable Boosted Tree (`enable_global_explain = TRUE`)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_xai_credit_xgb`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_flag'],
  max_iterations = 5,
  max_tree_depth = 3,
  learn_rate = 0.15,
  auto_class_weights = TRUE,
  enable_global_explain = TRUE,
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
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 2. Local Row-Level TreeSHAP Explanations via ML.EXPLAIN_PREDICT
SELECT
  application_id,
  default_flag,
  predicted_default_flag,
  probability,
  baseline_prediction_value,
  prediction_value,
  top_feature_attributions
FROM ML.EXPLAIN_PREDICT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_xai_credit_xgb`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
    LIMIT 10
  ),
  STRUCT(3 AS top_k_features)
)
ORDER BY probability DESC;

-- 3. Portfolio-Level Global Attributions (`ML.GLOBAL_EXPLAIN`) & Split Gain (`ML.FEATURE_IMPORTANCE`)
SELECT feature, ROUND(attribution, 5) AS global_attribution
FROM ML.GLOBAL_EXPLAIN(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_xai_credit_xgb`)
ORDER BY global_attribution DESC
LIMIT 10;

SELECT feature, importance_weight, ROUND(importance_gain, 4) AS importance_gain
FROM ML.FEATURE_IMPORTANCE(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_xai_credit_xgb`)
ORDER BY importance_gain DESC
LIMIT 10;

-- 4. Zero-DDL Segment Attribution via AI.KEY_DRIVERS (Verified `interest_label_col`)
WITH approval_segments AS (
  SELECT
    region,
    loan_purpose,
    CASE
      WHEN credit_score >= 720 THEN 'prime'
      WHEN credit_score >= 660 THEN 'near_prime'
      ELSE 'subprime'
    END AS credit_tier,
    loan_amount_usd,
    (CAST(SUBSTR(application_id, 5) AS INT64) > 60) AS is_interest_period
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
)
SELECT *
FROM AI.KEY_DRIVERS(
  (SELECT * FROM approval_segments),
  metric_col => 'loan_amount_usd',
  dimension_cols => ['region', 'loan_purpose', 'credit_tier'],
  interest_label_col => 'is_interest_period',
  top_k => 10
);

-- 5. Persisted GA Contribution Analysis (`sum_ratio`: Default Loss Rate = SUM(loss)/SUM(loan_amount))
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_loss_ratio_contrib`
OPTIONS (
  model_type = 'CONTRIBUTION_ANALYSIS',
  contribution_metric = 'SUM(default_loss_usd)/SUM(loan_amount_usd)',
  dimension_id_cols = ['region', 'loan_purpose', 'credit_tier'],
  is_test_col = 'is_test_period',
  min_apriori_support = 0.05
) AS
SELECT
  region,
  loan_purpose,
  CASE
    WHEN credit_score >= 720 THEN 'prime'
    WHEN credit_score >= 660 THEN 'near_prime'
    ELSE 'subprime'
  END AS credit_tier,
  loan_amount_usd,
  CAST(default_flag AS FLOAT64) * loan_amount_usd AS default_loss_usd,
  (CAST(SUBSTR(application_id, 5) AS INT64) > 60) AS is_test_period
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

SELECT
  contributors,
  metric_test,
  metric_control,
  metric_test_over_metric_control,
  metric_test_over_complement,
  metric_control_over_complement
FROM ML.GET_INSIGHTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_loss_ratio_contrib`)
ORDER BY ABS(metric_test - metric_control) DESC
LIMIT 10;

-- 6. Build 90-Day Synthetic FinTech Origination Campaign Series & Estimate Counterfactual Lift
--    via AI.CAUSAL_EFFECT (Verified `intervention_timestamp => TIMESTAMP '...'`)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_fintech_campaign_daily` AS
SELECT
  TIMESTAMP_ADD(TIMESTAMP '2026-01-01 00:00:00+00', INTERVAL day_idx DAY) AS event_ts,
  ROUND(
    125000.0
    + 12000.0 * SIN(2.0 * ACOS(-1) * MOD(day_idx, 7) / 7.0)
    + 250.0 * day_idx
    + IF(day_idx >= 59, 26500.0, 0.0)
    + MOD(day_idx * 17, 11) * 320.0,
    2
  ) AS daily_funded_usd
FROM UNNEST(GENERATE_ARRAY(0, 89)) AS day_idx;

SELECT *
FROM AI.CAUSAL_EFFECT(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_fintech_campaign_daily`,
  data_col => 'daily_funded_usd',
  timestamp_col => 'event_ts',
  intervention_timestamp => TIMESTAMP '2026-03-01 00:00:00+00',
  confidence_level => 0.95,
  output_time_series => TRUE
)
LIMIT 15;
