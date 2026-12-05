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
-- Lesson 08.2 Solution: Vertex AI Registry Registration, Labeling & Export
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Train solution credit model with embedded TRANSFORM and Vertex AI registration
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
TRANSFORM (
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS robust_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15,
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq-ai-solution-banking-credit',
  vertex_ai_model_version_aliases = ['challenger']
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Apply governance metadata and risk labels via ALTER MODEL
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
SET OPTIONS (
  description = 'Solution regulated banking credit model with embedded /transform preprocessing',
  labels = [('vertical', 'banking'), ('stage', 'challenger'), ('owner', 'solution')]
);

-- 3. Evaluate candidate model metrics prior to promotion
SELECT
  ROUND(precision, 4) AS precision,
  ROUND(recall, 4) AS recall,
  ROUND(accuracy, 4) AS accuracy,
  ROUND(f1_score, 4) AS f1_score,
  ROUND(roc_auc, 4) AS roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      delinquencies_2y,
      employment_years,
      loan_purpose,
      region,
      default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  )
);

-- 4. Export SavedModel + /transform graph to a versioned GCS prefix
EXPORT MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
OPTIONS (
  uri = 'gs://${GCS_BUCKET}/exported_models/solution_banking_credit_v1'
);
