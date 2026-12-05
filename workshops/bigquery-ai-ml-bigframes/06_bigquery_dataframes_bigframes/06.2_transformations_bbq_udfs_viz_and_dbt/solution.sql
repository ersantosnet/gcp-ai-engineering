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
-- Lesson 06.2 Solution: Telecom Risk-Band & Tower-Region Feature Table
-- ============================================================================

CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_2_telecom_features` AS
SELECT
  subscriber_id,
  UPPER(plan_tier) AS plan_tier_upper,
  SUBSTR(primary_tower_id, 5, 2) AS tower_region,
  tenure_months,
  dropped_call_rate,
  support_tickets_90d,
  monthly_charges_usd,
  ROUND(monthly_charges_usd * 12.0, 2) AS annual_value_usd,
  CASE
    WHEN dropped_call_rate >= 0.02 AND support_tickets_90d >= 3 THEN 'HIGH_RISK'
    WHEN dropped_call_rate >= 0.015 OR support_tickets_90d >= 4 THEN 'MEDIUM_RISK'
    ELSE 'LOW_RISK'
  END AS risk_band,
  churned
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`;

SELECT
  tower_region,
  risk_band,
  COUNT(*) AS subscribers,
  ROUND(SUM(annual_value_usd), 2) AS annual_revenue_usd,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS observed_churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_06_2_telecom_features`
GROUP BY tower_region, risk_band
ORDER BY observed_churn_rate DESC, annual_revenue_usd DESC;
