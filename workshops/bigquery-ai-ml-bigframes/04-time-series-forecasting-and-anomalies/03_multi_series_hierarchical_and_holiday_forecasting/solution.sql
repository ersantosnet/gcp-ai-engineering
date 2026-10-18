-- ============================================================================
-- Reference Solution (03_multi_series_hierarchical_and_holiday_forecasting)
-- ============================================================================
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
