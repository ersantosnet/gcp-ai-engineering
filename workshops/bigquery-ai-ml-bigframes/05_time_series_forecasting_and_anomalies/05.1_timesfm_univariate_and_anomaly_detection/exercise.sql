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
-- Lesson 05.1 Exercise: Bottle-Volume TimesFM Forecast & High-Precision Grid Alerting
-- ============================================================================

-- TODO 1: Replace this exploratory preview with an AI.FORECAST call over
-- `total_bottles` from `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
-- using `model => 'TimesFM 2.5'`, `id_cols => ['category_name']`, `horizon => 7`,
-- `confidence_level => 0.90`, `context_window => 128`, and cutoff `<= DATE('2024-06-15')`.
SELECT
  category_name,
  COUNT(*) AS historical_days,
  MIN(sale_date) AS first_date,
  MAX(sale_date) AS last_date,
  SUM(total_bottles) AS total_bottles_sold
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
GROUP BY category_name
ORDER BY total_bottles_sold DESC;

-- TODO 2: Add an AI.DETECT_ANOMALIES query over `energy_iot_grid_telemetry`
-- comparing history (`ts < TIMESTAMP('2026-01-03 00:00:00+00')`) against target
-- (`ts >= TIMESTAMP('2026-01-03 00:00:00+00')`) with `anomaly_prob_threshold => 0.99`
-- and `model => 'TimesFM 3.0'` to reduce false-positive noise alerts.
SELECT
  substation_id,
  COUNT(*) AS observed_hours,
  SUM(anomaly_flag) AS injected_spike_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
GROUP BY substation_id
ORDER BY substation_id;
