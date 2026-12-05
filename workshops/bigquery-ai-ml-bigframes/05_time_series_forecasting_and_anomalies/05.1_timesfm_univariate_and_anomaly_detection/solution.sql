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
-- Lesson 05.1 Solution: Bottle-Volume TimesFM Forecast, WAPE Backtest & High-Precision Alerts
-- ============================================================================

-- 1. Zero-shot 7-day bottle demand forecast per category using TimesFM 2.5
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 1) AS forecast_bottles,
  ROUND(prediction_interval_lower_bound, 1) AS lower_90_bottles,
  ROUND(prediction_interval_upper_bound, 1) AS upper_90_bottles,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS total_bottles
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-06-15')
  ),
  data_col => 'total_bottles',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 7,
  confidence_level => 0.90,
  context_window => 128
)
ORDER BY category_name, forecast_timestamp;

-- 2. Chronological 7-day WAPE backtest computed directly against held-out actuals
WITH fc AS (
  SELECT
    category_name,
    DATE(forecast_timestamp) AS sale_date,
    forecast_value
  FROM AI.FORECAST(
    (
      SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS total_bottles
      FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
      WHERE sale_date <= DATE('2024-06-15')
    ),
    data_col => 'total_bottles',
    timestamp_col => 'sale_date',
    model => 'TimesFM 2.5',
    id_cols => ['category_name'],
    horizon => 7,
    confidence_level => 0.90,
    context_window => 128
  )
),
actuals AS (
  SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS actual_bottles
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date > DATE('2024-06-15') AND sale_date <= DATE('2024-06-22')
)
SELECT
  fc.category_name,
  COUNT(*) AS evaluated_days,
  ROUND(
    SAFE_DIVIDE(SUM(ABS(actuals.actual_bottles - fc.forecast_value)), SUM(ABS(actuals.actual_bottles))),
    4
  ) AS wape
FROM fc
JOIN actuals
  USING (category_name, sale_date)
GROUP BY fc.category_name
ORDER BY wape ASC;

-- 3. High-precision anomaly screening on Energy IoT substations (anomaly_prob_threshold => 0.99)
SELECT
  substation_id,
  time_series_timestamp,
  ROUND(time_series_data, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM AI.DETECT_ANOMALIES(
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts < TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts >= TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  data_col => 'load_mw',
  timestamp_col => 'ts',
  model => 'TimesFM 3.0',
  id_cols => ['substation_id'],
  anomaly_prob_threshold => 0.99
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, time_series_timestamp;
