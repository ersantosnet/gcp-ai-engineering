-- ============================================================================
-- Reference Solution (04_explain_forecast_and_time_series_anomalies)
-- ============================================================================
-- ============================================================================
SELECT
  category_name,
  DATE(time_series_timestamp) AS event_date,
  time_series_type,
  ROUND(holiday_effect, 2) AS holiday_lift_usd,
  ROUND(time_series_data, 2) AS total_expected_sales_usd
FROM ML.EXPLAIN_FORECAST(
  MODEL `bq_ai_workshop.multi_category_hierarchical_arima`,
  STRUCT(30 AS horizon, 0.95 AS confidence_level)
)
WHERE category_name IS NOT NULL
  AND holiday_effect > 0
ORDER BY holiday_lift_usd DESC
LIMIT 10;
