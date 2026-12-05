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
-- Lesson 05.2 Solution: Multi-Category TimesFM 3.0 Forecast with Past & Future Covariates
-- ============================================================================

-- 1. Unified historical + future calendar grid for TimesFM 3.0 multi-series forecasting
WITH unified_sales AS (
  SELECT
    category_name,
    sale_date,
    total_sales_usd,
    CAST(total_bottles AS FLOAT64) AS total_bottles,
    SAFE_DIVIDE(total_sales_usd, NULLIF(CAST(total_bottles AS FLOAT64), 0.0)) AS usd_per_bottle,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) = 6, 1, 0) AS FLOAT64) AS is_friday
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-06-15')
  UNION ALL
  SELECT
    c.category_name,
    f_date AS sale_date,
    CAST(NULL AS FLOAT64) AS total_sales_usd,
    CAST(NULL AS FLOAT64) AS total_bottles,
    CAST(NULL AS FLOAT64) AS usd_per_bottle,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) = 6, 1, 0) AS FLOAT64) AS is_friday
  FROM (
    SELECT DISTINCT category_name
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  ) AS c
  CROSS JOIN UNNEST(
    GENERATE_DATE_ARRAY(DATE('2024-06-16'), DATE('2024-06-22'), INTERVAL 1 DAY)
  ) AS f_date
)
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd.value, 2) AS forecast_sales_usd,
  ROUND(total_sales_usd.prediction_interval_lower_bound, 2) AS sales_lower_90,
  ROUND(total_sales_usd.prediction_interval_upper_bound, 2) AS sales_upper_90,
  ROUND(total_bottles.value, 1) AS forecast_bottles,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM unified_sales),
  model => 'TimesFM 3.0',
  timestamp_col => 'sale_date',
  target_cols => ['total_sales_usd', 'total_bottles'],
  past_covariate_cols => ['usd_per_bottle'],
  future_covariate_cols => ['is_weekend', 'is_friday'],
  id_cols => ['category_name'],
  horizon => 7,
  confidence_level => 0.90
)
ORDER BY category_name, sale_date;
