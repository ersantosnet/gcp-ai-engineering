-- ============================================================================
-- Exercise 04.1: Bottle Volume Forecasting & Backtesting with AI.FORECAST
-- ============================================================================
-- TASK:
-- Split `bq_ai_workshop.v_daily_category_sales` at `DATE('2024-06-15')` and use
-- `AI.FORECAST` (`model => 'TimesFM 2.5'`, `horizon => 15`) to forecast `total_bottles`
-- per `category_name`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH history_bottles AS (
  SELECT sale_date, category_name, total_bottles
  FROM `bq_ai_workshop.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-06-15')
)
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 0) AS forecasted_bottles,
  ROUND(prediction_interval_lower_bound, 0) AS lower_bottles,
  ROUND(prediction_interval_upper_bound, 0) AS upper_bottles
FROM AI.FORECAST(
  TABLE history_bottles,
  data_col => 'total_bottles',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  model => 'TimesFM 2.5',
  horizon => 15
)
ORDER BY category_name, forecast_timestamp;
