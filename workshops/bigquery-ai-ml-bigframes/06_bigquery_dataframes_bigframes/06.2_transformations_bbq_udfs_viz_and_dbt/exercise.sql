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
-- Lesson 06.2 Exercise: Telecom Risk-Band & Tower-Region Feature Table
-- ============================================================================

-- TODO: Materialize `${PROJECT_ID}.${BQ_DATASET}.solution_06_2_telecom_features`
-- extracting `tower_region` from `primary_tower_id`, computing `risk_band` via
-- `CASE WHEN dropped_call_rate >= 0.02 AND support_tickets_90d >= 3 THEN 'HIGH_RISK' ...`,
-- and calculating `revenue_at_risk_usd` (`monthly_charges_usd * 12`).
SELECT
  primary_tower_id,
  plan_tier,
  COUNT(*) AS subscriber_count
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY primary_tower_id, plan_tier
ORDER BY primary_tower_id, plan_tier;
