-- ============================================================================
-- Sub-Module 04.2: Parametric ARIMA_PLUS, ARIMA_PLUS_XREG & Bounded Limits
-- ============================================================================

-- 1. Train an ARIMA_PLUS Model with Non-Negative Lower Bound & US Holiday Adjustment
CREATE OR REPLACE MODEL `bq_ai_workshop.bourbon_sales_arima_plus`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  holiday_region = 'US',
  auto_arima = TRUE,
  decompose_time_series = TRUE,
  forecast_limit_lower_bound = 0.0
) AS
SELECT sale_date, total_sales_usd
FROM `bq_ai_workshop.v_daily_category_sales`
WHERE category_name = 'STRAIGHT BOURBON WHISKIES';

-- 2. Inspect Candidate ARIMA(p,d,q) Orders & AIC via ML.ARIMA_EVALUATE
SELECT
  non_seasonal_p,
  non_seasonal_d,
  non_seasonal_q,
  has_drift,
  log_likelihood,
  aic,
  variance,
  seasonal_periods
FROM ML.ARIMA_EVALUATE(MODEL `bq_ai_workshop.bourbon_sales_arima_plus`, STRUCT(FALSE AS show_all_candidate_models));

-- 3. Generate 30-Day Bounded Forecast with ML.FORECAST
SELECT
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(standard_error, 2) AS std_error,
  ROUND(prediction_interval_lower_bound, 2) AS lower_bound,
  ROUND(prediction_interval_upper_bound, 2) AS upper_bound
FROM ML.FORECAST(
  MODEL `bq_ai_workshop.bourbon_sales_arima_plus`,
  STRUCT(30 AS horizon, 0.95 AS confidence_level)
)
ORDER BY forecast_timestamp;
