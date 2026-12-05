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
-- Lesson 05.4 Exercise: Change Points, Decomposition & Retail Demand Anomalies
-- ============================================================================

-- TODO 1: Run `ML.DETECT_CHANGE_POINTS` on `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
-- using the empirically verified arguments `data_col => 'total_sales_usd'`,
-- `timestamp_col => 'sale_date'`, and `id_cols => ['category_name']`.
-- TODO 2: Train `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima` (`ARIMA_PLUS`,
-- `decompose_time_series = TRUE`, `holiday_region = 'US'`, `auto_arima_max_order = 2`),
-- then run `ML.EXPLAIN_FORECAST` and `ML.DETECT_ANOMALIES` (`anomaly_prob_threshold = 0.98`).
SELECT
  category_name,
  COUNT(*) AS observed_days,
  ROUND(AVG(total_sales_usd), 2) AS avg_daily_sales_usd,
  ROUND(STDDEV(total_sales_usd), 2) AS stddev_daily_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
GROUP BY category_name
ORDER BY avg_daily_sales_usd DESC;
