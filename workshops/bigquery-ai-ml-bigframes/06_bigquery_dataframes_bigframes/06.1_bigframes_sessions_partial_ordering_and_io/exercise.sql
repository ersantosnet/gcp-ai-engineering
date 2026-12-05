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
-- Lesson 06.1 Exercise: Tower-Level Churn & Drop-Rate Aggregation (SQL Baseline)
-- ============================================================================

-- TODO: Materialize `${PROJECT_ID}.${BQ_DATASET}.solution_06_1_tower_summary` grouping
-- `telecom_churn_events` by `primary_tower_id` and `plan_tier` to compute `subscribers`,
-- `avg_dropped_call_rate`, `avg_support_tickets_90d`, and `churn_rate` (matching your
-- partial-ordering BigFrames pipeline in exercise.py).
SELECT
  primary_tower_id,
  COUNT(*) AS subscribers
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY primary_tower_id
ORDER BY primary_tower_id;
