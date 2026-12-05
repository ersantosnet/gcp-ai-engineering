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
-- Lesson 06.1 Solution: Tower-Level Telecom Health Summary Table
-- ============================================================================

CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_1_tower_summary` AS
SELECT
  primary_tower_id,
  plan_tier,
  COUNT(*) AS subscribers,
  ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
  ROUND(AVG(CAST(support_tickets_90d AS FLOAT64)), 2) AS avg_support_tickets_90d,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY primary_tower_id, plan_tier;

SELECT *
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_06_1_tower_summary`
ORDER BY churn_rate DESC, avg_dropped_call_rate DESC
LIMIT 10;
