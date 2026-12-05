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
-- Lesson 06.3 Demo: Compiled BQML TRANSFORM Equivalent & Model Lifecycle Governance
-- Vertical: Telecom Subscriber Churn (`telecom_churn_events`)
-- ============================================================================

-- 1. SQL equivalent of fast bigframes.ml Pipeline (ColumnTransformer + LogisticRegression)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_sql`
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
  max_iterations = 5,
  auto_class_weights = TRUE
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

-- 2. Govern model metadata and labels via ALTER MODEL
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_sql`
SET OPTIONS (
  description = 'Telecom churn classifier compiled with leakage-free TRANSFORM preprocessing',
  labels = [('vertical', 'telecom'), ('lesson', '06_3'), ('owner', 'workshop')]
);

-- 3. Inspect persisted model training runs via ML.TRAINING_INFO and source table metadata
--    (For dataset-wide model inventory, call `bq_client.list_models(dataset_id)` / REST v2 `models.list`.)
SELECT
  training_run,
  iteration,
  ROUND(loss, 4) AS train_loss,
  ROUND(eval_loss, 4) AS eval_loss,
  learning_rate,
  duration_ms
FROM ML.TRAINING_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_sql`)
ORDER BY training_run, iteration;

SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name = 'telecom_churn_events';

-- 4. Score held-out subscribers directly in SQL via ML.PREDICT (replays TRANSFORM automatically)
SELECT
  subscriber_id,
  primary_tower_id,
  plan_tier,
  churned AS actual_churned,
  predicted_churned,
  predicted_churned_probs
FROM ML.PREDICT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_sql`,
  (
    SELECT
      subscriber_id,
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
)
ORDER BY subscriber_id
LIMIT 10;

-- 5. Clean lifecycle retirement pattern (example on temporary staging alias)
DROP MODEL IF EXISTS `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_retired_staging_model`;
