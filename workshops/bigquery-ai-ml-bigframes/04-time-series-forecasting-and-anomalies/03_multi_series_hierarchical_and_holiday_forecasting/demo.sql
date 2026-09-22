-- ============================================================================
-- Sub-Module 04.3: Multi-Series, Hierarchical Reconciliation & Holiday Effects
-- ============================================================================

-- 1. Train a Multi-Series Hierarchical ARIMA_PLUS Model Across All Liquor Categories
CREATE OR REPLACE MODEL `bq_ai_workshop.multi_category_hierarchical_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  decompose_time_series = TRUE
) AS
SELECT
  sale_date,
  category_name,
  total_sales_usd
FROM `bq_ai_workshop.v_daily_category_sales`;

-- 2. Forecast All Individual Categories AND the Reconciled Rollup (`category_name IS NULL`)
SELECT
  IFNULL(category_name, '=== ALL CATEGORIES TOTAL (RECONCILED) ===') AS hierarchy_level,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd
FROM ML.FORECAST(
  MODEL `bq_ai_workshop.multi_category_hierarchical_arima`,
  STRUCT(7 AS horizon, 0.95 AS confidence_level)
)
ORDER BY forecast_timestamp, hierarchy_level;
