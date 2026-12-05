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
-- Lesson 05.3 Solution: Bounded Speed-Up Hierarchical ARIMA_PLUS & Diagnostics
-- ============================================================================

-- 1. Train speed-tuned hierarchical ARIMA_PLUS with non-negative forecast lower bound
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_bottles',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  time_series_length_fraction = 0.8,
  min_time_series_length = 30
) AS
SELECT
  sale_date,
  category_name,
  CAST(total_bottles AS FLOAT64) AS total_bottles
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15');

-- 2. Forecast 7 days for leaf categories and reconciled roll-up (verifying lower bound >= 0)
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  forecast_timestamp,
  ROUND(forecast_value, 1) AS forecast_bottles,
  ROUND(prediction_interval_lower_bound, 1) AS lower_90_bottles,
  ROUND(prediction_interval_upper_bound, 1) AS upper_90_bottles
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`,
  STRUCT(7 AS horizon, 0.90 AS confidence_level)
)
ORDER BY forecast_timestamp, hierarchy_level;

-- 3. Evaluate AIC and selected (p, d, q) orders across all modeled hierarchy levels
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  non_seasonal_p,
  non_seasonal_d,
  non_seasonal_q,
  ROUND(AIC, 2) AS aic,
  ROUND(variance, 2) AS variance
FROM ML.ARIMA_EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`,
  STRUCT(FALSE AS show_all_candidate_models)
)
ORDER BY aic ASC;
