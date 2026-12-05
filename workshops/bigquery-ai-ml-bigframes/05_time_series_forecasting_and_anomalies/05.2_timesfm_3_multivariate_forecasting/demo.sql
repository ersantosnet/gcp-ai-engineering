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
-- Lesson 05.2 Demo: TimesFM 3.0 Single- & Multi-Series Multivariate Forecasting
-- Vertical: Energy IoT Grid Telemetry & Supply Chain Multi-Category Demand
-- ============================================================================

-- 1. Single-series TimesFM 3.0 multivariate forecast on SUB-NORTH-01
--    Targets: load_mw, solar_mw | Past cov: wind_mw | Future cov: temp_c, is_peak_hour
WITH single_series_grid AS (
  SELECT
    ts,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c,
    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
  WHERE substation_id = 'SUB-NORTH-01'
  UNION ALL
  SELECT
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM UNNEST(
    GENERATE_TIMESTAMP_ARRAY(
      TIMESTAMP('2026-01-06 00:00:00+00'),
      TIMESTAMP('2026-01-06 11:00:00+00'),
      INTERVAL 1 HOUR
    )
  ) AS f_ts
)
SELECT
  ts,
  ROUND(load_mw.value, 2) AS forecast_load_mw,
  ROUND(load_mw.prediction_interval_lower_bound, 2) AS load_lower_90,
  ROUND(load_mw.prediction_interval_upper_bound, 2) AS load_upper_90,
  ROUND(solar_mw.value, 2) AS forecast_solar_mw,
  time_series_type,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM single_series_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c', 'is_peak_hour'],
  horizon => 12,
  confidence_level => 0.90
)
ORDER BY ts;

-- 2. Multi-series TimesFM 3.0 multivariate forecast across both grid substations
WITH multi_substation_grid AS (
  SELECT
    substation_id,
    ts,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c,
    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
  UNION ALL
  SELECT
    s.substation_id,
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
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
SELECT
  substation_id,
  ts,
  ROUND(load_mw.value, 2) AS forecast_load_mw,
  ROUND(solar_mw.value, 2) AS forecast_solar_mw,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM multi_substation_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c', 'is_peak_hour'],
  id_cols => ['substation_id'],
  horizon => 12,
  confidence_level => 0.90
)
ORDER BY substation_id, ts;

-- 3. Multi-series daily supply-chain forecast using GENERATE_DATE_ARRAY + calendar covariate
WITH retail_unified AS (
  SELECT
    category_name,
    sale_date,
    total_sales_usd,
    CAST(total_bottles AS FLOAT64) AS total_bottles,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
  UNION ALL
  SELECT
    c.category_name,
    f_date AS sale_date,
    CAST(NULL AS FLOAT64) AS total_sales_usd,
    CAST(NULL AS FLOAT64) AS total_bottles,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend
  FROM (
    SELECT DISTINCT category_name
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  ) AS c
  CROSS JOIN UNNEST(
    GENERATE_DATE_ARRAY(DATE('2024-06-01'), DATE('2024-06-14'), INTERVAL 1 DAY)
  ) AS f_date
)
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd.value, 2) AS forecast_sales_usd,
  ROUND(total_bottles.value, 1) AS forecast_bottles,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM retail_unified),
  model => 'TimesFM 3.0',
  timestamp_col => 'sale_date',
  target_cols => ['total_sales_usd', 'total_bottles'],
  future_covariate_cols => ['is_weekend'],
  id_cols => ['category_name'],
  horizon => 14,
  confidence_level => 0.90
)
ORDER BY category_name, sale_date
LIMIT 28;
