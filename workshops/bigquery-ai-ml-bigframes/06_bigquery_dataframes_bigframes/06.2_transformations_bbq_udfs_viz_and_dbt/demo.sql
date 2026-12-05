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
-- Lesson 06.2 Demo: Vectorized String/Date & bbq Pushdown SQL Equivalent
-- Vertical: Telecom Churn Telemetry & Urban Mobility Monthly Trends
-- ============================================================================

-- 1. Vectorized string parsing, risk-tier classification, and STRUCT packaging
SELECT
  subscriber_id,
  UPPER(plan_tier) AS plan_tier_upper,
  SUBSTR(primary_tower_id, 5, 2) AS tower_region,
  CASE
    WHEN dropped_call_rate >= 0.02 AND support_tickets_90d >= 3 THEN 'HIGH_RISK'
    WHEN dropped_call_rate >= 0.015 OR support_tickets_90d >= 4 THEN 'MEDIUM_RISK'
    ELSE 'LOW_RISK'
  END AS risk_band,
  STRUCT(
    tenure_months AS tenure_months,
    dropped_call_rate AS dropped_call_rate,
    monthly_charges_usd AS monthly_charges_usd
  ) AS telemetry_struct,
  churned
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
ORDER BY dropped_call_rate DESC
LIMIT 15;

-- 2. Monthly urban mobility rollup matching bbq.date_trunc(..., 'MONTH') + server-side plot input
SELECT
  DATE_TRUNC(trip_date, MONTH) AS trip_month,
  rider_type,
  SUM(trip_count) AS monthly_trips,
  ROUND(AVG(avg_trip_minutes), 2) AS avg_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
WHERE rider_type IS NOT NULL
GROUP BY trip_month, rider_type
ORDER BY trip_month, rider_type;
