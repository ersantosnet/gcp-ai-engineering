-- ============================================================================
-- Exercise 05.1: BigFrames Session Configuration & Safe Server-Side Aggregation
-- ============================================================================
-- Python BigFrames Hands-On Exercise (see also `solution.py`):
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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
