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
-- Lesson 05.1 Demo: Zero-Shot TimesFM Univariate Forecasting & Anomaly Detection
-- Vertical: Supply Chain Demand (v_daily_category_sales) & Energy IoT Grid
-- ============================================================================

-- 1. Zero-shot multi-series univariate forecast using TimesFM 2.5 (strict historical cutoff)
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-05-31')
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 14,
  confidence_level => 0.95,
  context_window => 256
)
ORDER BY category_name, forecast_timestamp
LIMIT 28;

-- 2. Chronological leakage-free backtest with AI.EVALUATE over the 14-day June 2024 holdout
SELECT
  category_name,
  ROUND(mean_absolute_error, 2) AS mae_usd,
  ROUND(root_mean_squared_error, 2) AS rmse_usd,
  ROUND(mean_absolute_percentage_error, 4) AS mape,
  ROUND(symmetric_mean_absolute_percentage_error, 4) AS smape
FROM AI.EVALUATE(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-05-31')
  ),
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date > DATE('2024-05-31') AND sale_date <= DATE('2024-06-14')
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 14,
  context_window => 256
)
ORDER BY mae_usd ASC;

-- 3. Zero-shot point anomaly screening on Energy IoT substation hourly load
SELECT
  substation_id,
  time_series_timestamp,
  ROUND(time_series_data, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability,
  ai_detect_anomalies_status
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
  model => 'TimesFM 2.5',
  id_cols => ['substation_id'],
  anomaly_prob_threshold => 0.95
)
ORDER BY is_anomaly DESC, anomaly_probability DESC, time_series_timestamp
LIMIT 20;
