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
-- Lesson 08.2 Demo: Vertex AI Model Registry, Promotion Aliases & EXPORT MODEL
-- Vertical: Regulated Banking (`fintech_credit_applications`)
-- ============================================================================

-- 1. Train credit classifier with embedded TRANSFORM(...) registered in Vertex AI Model Registry
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
TRANSFORM (
  ML.STANDARD_SCALER(annual_income_usd) OVER () AS scaled_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15,
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq-ai-demo-banking-credit',
  vertex_ai_model_version_aliases = ['challenger']
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Stamp governance description and audit labels via ALTER MODEL
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
SET OPTIONS (
  description = 'Regulated banking credit classifier with embedded /transform preprocessing registered in Vertex AI',
  labels = [('vertical', 'banking'), ('stage', 'challenger'), ('lesson', '08_2')]
);

-- 3. Inspect model training convergence via ML.TRAINING_INFO
--    Note: BigQuery does not expose an `INFORMATION_SCHEMA.MODELS` view; list/inspect
--    model catalog metadata via `bigquery.Client.list_models()` / REST v2 `models.list`.
SELECT
  iteration,
  ROUND(loss, 4) AS training_loss,
  ROUND(eval_loss, 4) AS eval_loss,
  ROUND(learning_rate, 4) AS learning_rate,
  duration_ms
FROM ML.TRAINING_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`)
ORDER BY iteration ASC;

-- 4. Evaluate offline calibration & ROC-AUC prior to alias promotion
SELECT
  ROUND(precision, 4) AS precision,
  ROUND(recall, 4) AS recall,
  ROUND(accuracy, 4) AS accuracy,
  ROUND(f1_score, 4) AS f1_score,
  ROUND(roc_auc, 4) AS roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      delinquencies_2y,
      loan_purpose,
      region,
      default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  )
);

-- 5. Batch portfolio scoring via ML.PREDICT (reuses embedded TRANSFORM automatically)
SELECT
  application_id,
  predicted_default_flag,
  ROUND(
    (SELECT p.prob FROM UNNEST(predicted_default_flag_probs) AS p WHERE p.label = 1),
    4
  ) AS default_probability
FROM ML.PREDICT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`,
  (
    SELECT
      application_id,
      annual_income_usd,
      debt_to_income,
      credit_score,
      delinquencies_2y,
      loan_purpose,
      region
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    LIMIT 10
  )
)
ORDER BY default_probability DESC;

-- 6. Export portable SavedModel + /transform preprocessing graph to GCS for Vertex online serving
EXPORT MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
OPTIONS (
  uri = 'gs://${GCS_BUCKET}/exported_models/demo_banking_credit_v1'
);
