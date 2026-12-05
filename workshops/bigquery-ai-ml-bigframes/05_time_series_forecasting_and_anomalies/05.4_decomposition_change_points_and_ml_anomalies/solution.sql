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
-- Lesson 05.4 Solution: Change Points, Decomposition & Retail Demand Anomalies
-- ============================================================================

-- 1. Zero-DDL structural change-point audit using verified `data_col` & `timestamp_col`
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name']
)
ORDER BY category_name, begin_timestamp
LIMIT 25;

-- 2. Train decomposed GA ARIMA_PLUS model over daily retail category sales
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  auto_arima_max_order = 2,
  decompose_time_series = TRUE
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`;

-- 3. Inspect trend, weekly seasonality, holiday effect, spikes, and step changes
SELECT
  category_name,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS sales_usd,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_weekly, 2) AS weekly_seasonality,
  ROUND(holiday_effect, 2) AS holiday_lift,
  ROUND(spikes_and_dips, 2) AS spikes_and_dips,
  ROUND(step_changes, 2) AS step_changes
FROM ML.EXPLAIN_FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
WHERE category_name = 'AMERICAN VODKAS'
ORDER BY time_series_timestamp DESC
LIMIT 20;

-- 4. Detect statistical point anomalies at 0.98 probability threshold
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd, 2) AS actual_sales_usd,
  ROUND(lower_bound, 2) AS expected_lower_usd,
  ROUND(upper_bound, 2) AS expected_upper_usd,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM ML.DETECT_ANOMALIES(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`,
  STRUCT(0.98 AS anomaly_prob_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, sale_date
LIMIT 15;
