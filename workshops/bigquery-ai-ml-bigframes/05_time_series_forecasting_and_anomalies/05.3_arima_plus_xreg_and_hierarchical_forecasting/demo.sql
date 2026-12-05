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
-- Lesson 05.3 Demo: ARIMA_PLUS (Hierarchical, Holidays, Speed-Up, Bounds) & ARIMA_PLUS_XREG
-- Vertical: Supply Chain Category Hierarchy & Energy IoT Grid Regressors
-- ============================================================================

-- 1. Train a hierarchical, US-holiday-aware, speed-tuned, non-negative ARIMA_PLUS model
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  time_series_length_fraction = 0.75,
  min_time_series_length = 30
) AS
SELECT
  sale_date,
  category_name,
  total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-05-31');

-- 2. Forecast individual categories AND the reconciled all-categories parent roll-up
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
ORDER BY forecast_timestamp, hierarchy_level
LIMIT 25;

-- 3. Audit per-series ARIMA orders, AIC, variance, and convergence status
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  non_seasonal_p,
  non_seasonal_d,
  non_seasonal_q,
  has_drift,
  ROUND(log_likelihood, 2) AS log_likelihood,
  ROUND(AIC, 2) AS aic,
  ROUND(variance, 2) AS variance,
  seasonal_periods
FROM ML.ARIMA_EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`,
  STRUCT(FALSE AS show_all_candidate_models)
)
ORDER BY aic ASC;

-- 4. Inspect US holiday windows modeled by ARIMA_PLUS
SELECT
  region,
  holiday_name,
  primary_date,
  preholiday_days,
  postholiday_days
FROM ML.HOLIDAY_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`)
ORDER BY primary_date
LIMIT 15;

-- 5. Train a multi-substation ARIMA_PLUS_XREG model on Energy IoT grid telemetry
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'ts',
  time_series_data_col = 'load_mw',
  time_series_id_col = 'substation_id',
  auto_arima_max_order = 2
) AS
SELECT
  ts,
  substation_id,
  load_mw,
  temp_c,
  solar_mw,
  wind_mw
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`;

-- 6. Inspect fitted AR/MA and external regressor weights (temp_c, solar_mw, wind_mw)
SELECT
  substation_id,
  ar_coefficients,
  ma_coefficients,
  ROUND(intercept_or_drift, 4) AS intercept_or_drift,
  processed_input,
  weight
FROM ML.ARIMA_COEFFICIENTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`)
ORDER BY substation_id, processed_input;

-- 7. Forecast 12 future hours with known future weather & generation schedules
SELECT
  substation_id,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_load_mw,
  ROUND(prediction_interval_lower_bound, 2) AS lower_90_mw,
  ROUND(prediction_interval_upper_bound, 2) AS upper_90_mw
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`,
  STRUCT(12 AS horizon, 0.90 AS confidence_level),
  (
    SELECT
      s.substation_id,
      f_ts AS ts,
      ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
      ROUND(
        IF(
          EXTRACT(HOUR FROM f_ts) BETWEEN 6 AND 18,
          32.0 * SIN(ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 6) / 12.0),
          0.0
        ),
        2
      ) AS solar_mw,
      ROUND(14.0 + 5.0 * COS(EXTRACT(HOUR FROM f_ts) / 8.0), 2) AS wind_mw
    FROM (
      SELECT DISTINCT substation_id
      FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    ) AS s
    CROSS JOIN UNNEST(
      GENERATE_TIMESTAMP_ARRAY(
        TIMESTAMP('2026-01-06 00:00:00+00'),
        TIMESTAMP('2026-01-06 11:00:00+00'),
        INTERVAL 1 HOUR
      )
    ) AS f_ts
  )
)
ORDER BY substation_id, forecast_timestamp;
