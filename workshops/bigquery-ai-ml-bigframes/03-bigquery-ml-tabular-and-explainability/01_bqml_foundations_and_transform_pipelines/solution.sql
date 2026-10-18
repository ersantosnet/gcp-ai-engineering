-- ============================================================================
-- Reference Solution (01_bqml_foundations_and_transform_pipelines)
-- ============================================================================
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
