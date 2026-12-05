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
-- Lesson 06.3 Solution: Governed Telecom Churn Logistic Regression Model Lifecycle
-- ============================================================================

-- 1. Create or replace governed logistic regression model with TRANSFORM preprocessing
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_06_3_telecom_churn_logreg`
TRANSFORM (
  ML.STANDARD_SCALER(tenure_months) OVER () AS tenure_z,
  ML.STANDARD_SCALER(dropped_call_rate) OVER () AS drop_rate_z,
  ML.STANDARD_SCALER(support_tickets_90d) OVER () AS tickets_z,
  ML.STANDARD_SCALER(monthly_charges_usd) OVER () AS charges_z,
  ML.ONE_HOT_ENCODER(plan_tier, 'none', 10, 0) OVER () AS plan_oh,
  ML.ONE_HOT_ENCODER(primary_tower_id, 'none', 10, 0) OVER () AS tower_oh,
  churned
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['churned'],
  auto_class_weights = TRUE,
  max_iterations = 5
) AS
SELECT
  tenure_months,
  dropped_call_rate,
  support_tickets_90d,
  monthly_charges_usd,
  plan_tier,
  primary_tower_id,
  churned
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
WHERE subscriber_id <= 'SUB-00080';

-- 2. Attach governance metadata via ALTER MODEL
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_06_3_telecom_churn_logreg`
SET OPTIONS (
  description = 'Governed BigFrames/BQML logistic regression telecom churn baseline',
  labels = [('vertical', 'telecom'), ('lesson', '06_3'), ('scope', 'solution')]
);

-- 3. Evaluate held-out performance via ML.EVALUATE
SELECT
  ROUND(precision, 4) AS precision,
  ROUND(recall, 4) AS recall,
  ROUND(accuracy, 4) AS accuracy,
  ROUND(f1_score, 4) AS f1_score,
  ROUND(roc_auc, 4) AS roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_06_3_telecom_churn_logreg`,
  (
    SELECT
      tenure_months,
      dropped_call_rate,
      support_tickets_90d,
      monthly_charges_usd,
      plan_tier,
      primary_tower_id,
      churned
    FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
    WHERE subscriber_id > 'SUB-00080'
  )
);
