-- ============================================================================
-- Reference Solution (04_unsupervised_learning_and_recommenders)
-- ============================================================================
-- ============================================================================
CREATE OR REPLACE MODEL `bq_ai_workshop.product_pca_2d`
OPTIONS (
  model_type = 'PCA',
  num_principal_components = 2,
  scale_features = TRUE
) AS
SELECT retail_price, cost, department
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0 AND cost > 0;

SELECT *
FROM ML.PREDICT(
  MODEL `bq_ai_workshop.product_pca_2d`,
  (SELECT product_id, product_name, retail_price, cost, department FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 10)
);
