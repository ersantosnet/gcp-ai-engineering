-- ============================================================================
-- Exercise 05.2: Vectorized String Accessors & Struct Aggregation in BigFrames
-- ============================================================================
-- Python BigFrames Code (`exercise_and_solution.py`):
--
-- import bigframes.pandas as bpd
-- import bigframes.bigquery as bbq
-- bpd.options.bigquery.ordering_mode = "partial"
--
-- df = bpd.read_gbq("bq_ai_workshop.v_ecommerce_products")
-- df["clean_brand"] = df["brand"].fillna("GENERIC").str.upper()
-- df["price_struct"] = bbq.struct(df[["retail_price", "cost"]])
-- print(df[["product_name", "clean_brand", "price_struct"]].peek(5))

SELECT
  product_name,
  UPPER(IFNULL(brand, 'GENERIC')) AS clean_brand,
  STRUCT(retail_price, cost) AS price_struct
FROM `bq_ai_workshop.v_ecommerce_products`
LIMIT 5;
