-- ============================================================================
-- Reference Solution (02_data_manipulation_bbq_sql_and_remote_functions)
-- ============================================================================
SELECT
  product_name,
  UPPER(IFNULL(brand, 'GENERIC')) AS clean_brand,
  STRUCT(retail_price, cost) AS price_struct
FROM `bq_ai_workshop.v_ecommerce_products`
LIMIT 5;
