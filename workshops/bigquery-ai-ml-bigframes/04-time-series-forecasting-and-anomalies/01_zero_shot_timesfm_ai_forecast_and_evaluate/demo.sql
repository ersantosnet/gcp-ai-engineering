-- ============================================================================
-- Sub-Module 04.1: Zero-Shot TimesFM 2.5 (AI.FORECAST, AI.EVALUATE, AI.DETECT_ANOMALIES)
-- ============================================================================

-- 1. Mandatory Chronological Split into Historical Data & Actual Evaluation Data
WITH history_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
),
actual_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date > DATE('2024-05-31')
)
-- 2. Zero-Shot 14-Day Forecast using TimesFM 2.5 (`AI.FORECAST` in FROM clause with `=>`)
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_bound_95,
  ROUND(prediction_interval_upper_bound, 2) AS upper_bound_95
FROM AI.FORECAST(
  TABLE history_data,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  model => 'TimesFM 2.5',
  horizon => 14,
  confidence_level => 0.95
)
ORDER BY category_name, forecast_timestamp;

-- 3. Backtest Accuracy with AI.EVALUATE on Chronological History vs Actuals
WITH history_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
),
actual_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date > DATE('2024-05-31')
)
SELECT
  category_name,
  ROUND(mean_absolute_error, 2) AS mae,
  ROUND(root_mean_squared_error, 2) AS rmse,
  ROUND(mean_absolute_percentage_error, 4) AS mape
FROM AI.EVALUATE(
  history_data => TABLE history_data,
  actual_data => TABLE actual_data,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  model => 'TimesFM 2.5'
);

-- 4. Zero-Shot Anomaly Detection with AI.DETECT_ANOMALIES
WITH history_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
),
target_data AS (
  SELECT sale_date, category_name, total_sales_usd
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date > DATE('2024-05-31')
)
SELECT
  category_name,
  sale_date,
  total_sales_usd,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_prob
FROM AI.DETECT_ANOMALIES(
  history_data => TABLE history_data,
  target_data => TABLE target_data,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  anomaly_prob_threshold => 0.95
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_prob DESC;

-- 5. TimesFM 3.0 Multivariate Zero-Shot Forecasting with Exogenous Covariates (`future_covariates`)
WITH history_with_covariates AS (
  SELECT
    sale_date,
    category_name,
    total_sales_usd,
    IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1.0, 0.0) AS is_weekend_promo
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
)
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS timesfm3_forecast_sales_usd
FROM AI.FORECAST(
  TABLE history_with_covariates,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  model => 'TimesFM 3.0',
  horizon => 14,
  confidence_level => 0.95
)
ORDER BY category_name, forecast_timestamp;
