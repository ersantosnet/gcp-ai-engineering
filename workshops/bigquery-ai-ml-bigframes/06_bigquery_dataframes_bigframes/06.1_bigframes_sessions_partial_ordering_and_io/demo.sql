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
-- Lesson 06.1 Demo: Pushdown SQL Equivalent of BigFrames Partial-Ordering Aggregations
-- Vertical: Urban Mobility (`v_citibike_daily_trips`) & Telecom (`telecom_churn_events`)
-- ============================================================================

-- 1. Column-pruned, date-bounded rider summary pushed down into BigQuery slots (no global sort)
SELECT
  rider_type,
  COUNT(*) AS active_days,
  SUM(trip_count) AS total_trips,
  ROUND(AVG(avg_trip_minutes), 2) AS mean_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
WHERE rider_type IS NOT NULL
GROUP BY rider_type
ORDER BY total_trips DESC;

-- 2. Direct partition-filtered public CitiBike station summary (caller pays scan; $0 storage)
SELECT
  start_station_name,
  usertype AS rider_type,
  COUNT(*) AS trip_count,
  ROUND(AVG(tripduration) / 60.0, 2) AS avg_trip_minutes
FROM `bigquery-public-data.new_york_citibike.citibike_trips`
WHERE starttime BETWEEN DATETIME('2017-01-01 00:00:00') AND DATETIME('2017-01-14 23:59:59')
  AND start_station_name IS NOT NULL
GROUP BY start_station_name, rider_type
ORDER BY trip_count DESC
LIMIT 10;

-- 3. Telecom subscriber health summary across plan tiers (matching BigFrames partial-mode groupby)
SELECT
  plan_tier,
  COUNT(*) AS subscribers,
  ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
  ROUND(AVG(monthly_charges_usd), 2) AS avg_monthly_charges_usd,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY plan_tier
ORDER BY churn_rate DESC;
