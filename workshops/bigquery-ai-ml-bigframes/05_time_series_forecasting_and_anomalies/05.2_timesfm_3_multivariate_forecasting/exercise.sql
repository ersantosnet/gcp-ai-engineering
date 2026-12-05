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
-- Lesson 05.2 Exercise: Multi-Category TimesFM 3.0 Forecast with Future Calendar Covariates
-- ============================================================================

-- TODO 1: Build a CTE `unified_sales` that combines historical rows from
-- `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales` (`sale_date <= DATE('2024-06-15')`)
-- with 7 future dates via `GENERATE_DATE_ARRAY(DATE('2024-06-16'), DATE('2024-06-22'))`.
-- Set `total_sales_usd` and `total_bottles` to `CAST(NULL AS FLOAT64)` on future rows,
-- add a past covariate `usd_per_bottle` (`SAFE_DIVIDE(total_sales_usd, total_bottles)`),
-- and populate `is_weekend` and `is_friday` (`FLOAT64`) as future covariates.
-- TODO 2: Pass `(SELECT * FROM unified_sales)` to `AI.FORECAST` with `model => 'TimesFM 3.0'`,
-- `target_cols => ['total_sales_usd', 'total_bottles']`, `past_covariate_cols => ['usd_per_bottle']`,
-- `future_covariate_cols => ['is_weekend', 'is_friday']`, `id_cols => ['category_name']`, `horizon => 7`.
SELECT
  category_name,
  COUNT(*) AS historical_days,
  ROUND(AVG(SAFE_DIVIDE(total_sales_usd, NULLIF(total_bottles, 0))), 2) AS avg_usd_per_bottle
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
GROUP BY category_name
ORDER BY category_name;
