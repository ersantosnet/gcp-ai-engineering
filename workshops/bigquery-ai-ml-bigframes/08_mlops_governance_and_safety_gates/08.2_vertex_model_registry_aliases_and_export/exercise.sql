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
-- Lesson 08.2 Exercise: Vertex AI Registry Registration, Labeling & Export
-- ============================================================================
-- TODO 1: Train `solution_banking_credit_v1` (`LOGISTIC_REG`) with embedded
--         `TRANSFORM(...)` (`ML.ROBUST_SCALER` + `ML.MIN_MAX_SCALER`) and
--         `model_registry = 'VERTEX_AI'`, `vertex_ai_model_id = 'bq-ai-solution-banking-credit'`,
--         `vertex_ai_model_version_aliases = ['challenger']`.
-- TODO 2: Apply `ALTER MODEL` to set governance `labels` (`('stage', 'challenger')`),
--         evaluate with `ML.EVALUATE`, and export to
--         `gs://${GCS_BUCKET}/exported_models/solution_banking_credit_v1`.

SELECT
  loan_purpose,
  region,
  COUNT(*) AS applications,
  SUM(default_flag) AS defaults
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
GROUP BY loan_purpose, region
ORDER BY defaults DESC
LIMIT 10;
