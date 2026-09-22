-- ============================================================================
-- Sub-Module 04.4: Forecast Explainability (ML.EXPLAIN_FORECAST) & Anomaly Detection
-- ============================================================================

-- 1. Decompose Trend, Weekly Seasonality, Holiday Effect & Step Changes via ML.EXPLAIN_FORECAST
SELECT
  category_name,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS actual_or_forecast_value,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_weekly, 2) AS weekly_seasonality,
  ROUND(holiday_effect, 2) AS us_holiday_lift,
  ROUND(spikes_and_dips, 2) AS isolated_spike_or_dip,
  ROUND(step_changes, 2) AS structural_step_change
FROM ML.EXPLAIN_FORECAST(
  MODEL `bq_ai_workshop.multi_category_hierarchical_arima`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
WHERE category_name = 'AMERICAN VODKAS'
ORDER BY time_series_timestamp DESC
LIMIT 20;

-- 2. Detect Historical Sales Anomalies using ML.DETECT_ANOMALIES
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd, 2) AS actual_sales_usd,
  ROUND(lower_bound, 2) AS expected_lower,
  ROUND(upper_bound, 2) AS expected_upper,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM ML.DETECT_ANOMALIES(
  MODEL `bq_ai_workshop.multi_category_hierarchical_arima`,
  STRUCT(0.98 AS anomaly_prob_threshold)
)
WHERE is_anomaly = TRUE
  AND category_name IS NOT NULL
ORDER BY anomaly_probability DESC
LIMIT 15;
