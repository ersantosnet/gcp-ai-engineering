-- ============================================================================
-- Exercise 03.1: Standalone TRANSFORM_ONLY Pipeline Model
-- ============================================================================
-- TASK:
-- Create a standalone preprocessing model (`MODEL_TYPE = 'TRANSFORM_ONLY'`) named
-- `bq_ai_workshop.product_feature_preprocessor` that standard-scales `retail_price`
-- and `cost` and quantile-bucketizes `retail_price` into 4 quartiles, then call
-- `ML.TRANSFORM` on 10 rows of `bq_ai_workshop.v_ecommerce_products`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
CREATE OR REPLACE MODEL `bq_ai_workshop.product_feature_preprocessor`
TRANSFORM (
  product_id,
  ML.STANDARD_SCALER(retail_price) OVER () AS z_retail_price,
  ML.STANDARD_SCALER(cost) OVER () AS z_cost,
  ML.QUANTILE_BUCKETIZE(retail_price, 4) OVER () AS price_quartile,
  department
)
OPTIONS (
  model_type = 'TRANSFORM_ONLY'
) AS
SELECT product_id, retail_price, cost, department
FROM `bq_ai_workshop.v_ecommerce_products`;

SELECT *
FROM ML.TRANSFORM(
  MODEL `bq_ai_workshop.product_feature_preprocessor`,
  (SELECT product_id, retail_price, cost, department FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 10)
);
