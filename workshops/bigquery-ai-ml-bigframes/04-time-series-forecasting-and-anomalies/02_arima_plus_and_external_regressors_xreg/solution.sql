-- ============================================================================
-- Reference Solution (02_arima_plus_and_external_regressors_xreg)
-- ============================================================================
-- ============================================================================
CREATE OR REPLACE MODEL `bq_ai_workshop.bourbon_sales_xreg`
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  auto_arima = TRUE
) AS
SELECT
  sale_date,
  total_sales_usd,
  SAFE_DIVIDE(total_sales_usd, NULLIF(total_bottles, 0)) AS avg_bottle_price
FROM `bq_ai_workshop.v_daily_category_sales`
WHERE category_name = 'STRAIGHT BOURBON WHISKIES'
  AND sale_date <= DATE('2024-06-23');

SELECT
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd
FROM ML.FORECAST(
  MODEL `bq_ai_workshop.bourbon_sales_xreg`,
  STRUCT(7 AS horizon, 0.90 AS confidence_level),
  (
    SELECT
      sale_date,
      SAFE_DIVIDE(total_sales_usd, NULLIF(total_bottles, 0)) AS avg_bottle_price
    FROM `bq_ai_workshop.v_daily_category_sales`
    WHERE category_name = 'STRAIGHT BOURBON WHISKIES'
      AND sale_date > DATE('2024-06-23')
  )
);
