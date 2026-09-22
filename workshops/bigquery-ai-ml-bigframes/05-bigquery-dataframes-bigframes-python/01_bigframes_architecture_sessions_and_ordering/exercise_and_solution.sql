-- ============================================================================
-- Exercise 05.1: BigFrames Session Configuration & Safe Server-Side Aggregation
-- ============================================================================
-- Python BigFrames Exercise & Reference Solution (see also `exercise_and_solution.py`):
--
-- import bigframes.pandas as bpd
-- bpd.options.bigquery.ordering_mode = "partial"
-- bpd.options.display.repr_mode = "deferred"
--
-- df = bpd.read_gbq("bq_ai_workshop.v_ecommerce_products")
-- print(df.dtypes)
-- summary_df = (
--     df[df["retail_price"] > 20.0]
--     .groupby("department")
--     .agg({"retail_price": "mean", "cost": "mean"})
-- )
-- print(summary_df.peek(5))

SELECT
  department,
  ROUND(AVG(retail_price), 2) AS mean_retail_price,
  ROUND(AVG(cost), 2) AS mean_cost
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 20.0
GROUP BY department;
