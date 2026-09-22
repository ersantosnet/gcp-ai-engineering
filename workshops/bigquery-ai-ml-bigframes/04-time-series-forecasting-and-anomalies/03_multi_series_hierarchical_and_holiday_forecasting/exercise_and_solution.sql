-- ============================================================================
-- Exercise 04.3: Verifying Additive Coherence of Hierarchical Forecasts
-- ============================================================================
-- TASK:
-- Query `ML.FORECAST` on `bq_ai_workshop.multi_category_hierarchical_arima` (`horizon = 3`)
-- and compare `SUM(forecast_value)` where `category_name IS NOT NULL` against the
-- top-level rollup row (`WHERE category_name IS NULL`) for each `forecast_timestamp`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH forecasts AS (
  SELECT
    category_name,
    forecast_timestamp,
    forecast_value
  FROM ML.FORECAST(
    MODEL `bq_ai_workshop.multi_category_hierarchical_arima`,
    STRUCT(3 AS horizon, 0.95 AS confidence_level)
  )
)
SELECT
  forecast_timestamp,
  ROUND(SUM(IF(category_name IS NOT NULL, forecast_value, 0)), 2) AS sum_of_child_categories,
  ROUND(SUM(IF(category_name IS NULL, forecast_value, 0)), 2) AS reconciled_root_total
FROM forecasts
GROUP BY forecast_timestamp
ORDER BY forecast_timestamp;
