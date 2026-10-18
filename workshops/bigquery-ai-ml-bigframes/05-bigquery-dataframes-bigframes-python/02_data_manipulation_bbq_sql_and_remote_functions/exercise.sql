-- ============================================================================
-- Exercise 05.2: Vectorized String Accessors & Struct Aggregation in BigFrames
-- ============================================================================
-- Python BigFrames Code (`solution.py`):
--
-- import bigframes.pandas as bpd
-- import bigframes.bigquery as bbq
-- bpd.options.bigquery.ordering_mode = "partial"
--
-- df = bpd.read_gbq("bq_ai_workshop.v_ecommerce_products")
-- df["clean_brand"] = df["brand"].fillna("GENERIC").str.upper()
-- df["price_struct"] = bbq.struct(df[["retail_price", "cost"]])
-- print(df[["product_name", "clean_brand", "price_struct"]].peek(5))

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
