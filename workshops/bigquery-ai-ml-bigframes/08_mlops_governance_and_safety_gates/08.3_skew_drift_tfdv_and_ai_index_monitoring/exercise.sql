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
-- Lesson 08.3 Exercise: Skew, Drift, TFDV Validation & Fail-Closed Index Health
-- ============================================================================
-- TODO 1: Create `solution_banking_drift_window` with a strong shift on
--         `debt_to_income` (+0.28) and `region` (`'west'` 75% share).
-- TODO 2: Run `ML.VALIDATE_DATA_DRIFT` comparing `fintech_credit_applications`
--         against `solution_banking_drift_window` with `0.15` thresholds and
--         filter `WHERE is_anomaly = TRUE`.
-- TODO 3: Validate TFDV statistics via `ML.TFDV_DESCRIBE` + `ML.TFDV_VALIDATE`.

SELECT
  region,
  COUNT(*) AS app_count,
  ROUND(AVG(debt_to_income), 3) AS avg_dti
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
GROUP BY region
ORDER BY app_count DESC;
