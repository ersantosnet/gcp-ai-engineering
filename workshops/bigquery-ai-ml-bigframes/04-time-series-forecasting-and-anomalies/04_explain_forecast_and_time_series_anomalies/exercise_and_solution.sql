-- ============================================================================
-- Exercise 04.4: Quantifying Top US Holiday Sales Lift with ML.EXPLAIN_FORECAST
-- ============================================================================
-- TASK:
-- Query `ML.EXPLAIN_FORECAST` on `bq_ai_workshop.multi_category_hierarchical_arima`
-- (`horizon = 30`) and find the top 10 dates with the largest positive `holiday_effect`
-- across all categories.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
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
