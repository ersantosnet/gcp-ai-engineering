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
-- Lesson 05.3 Exercise: Bounded Speed-Up ARIMA_PLUS & Multi-Substation ARIMA_PLUS_XREG
-- ============================================================================

-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`
-- (`model_type = 'ARIMA_PLUS'`) over `total_bottles` in `v_daily_category_sales`
-- (`sale_date <= DATE('2024-06-15')`) with:
--   - `time_series_id_col = ['category_name']`
--   - `hierarchical_time_series_cols = ['category_name']`
--   - `holiday_region = 'US'`
--   - `forecast_limit_lower_bound = 0`
--   - `auto_arima_max_order = 2` and `time_series_length_fraction = 0.8`
-- TODO 2: Run `ML.FORECAST(..., STRUCT(7 AS horizon, 0.90 AS confidence_level))`
-- and `ML.ARIMA_EVALUATE` to confirm every lower bound is >= 0 and check AIC.
SELECT
  category_name,
  COUNT(*) AS days_available,
  MIN(total_bottles) AS min_bottles,
  MAX(total_bottles) AS max_bottles
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
GROUP BY category_name
ORDER BY category_name;
