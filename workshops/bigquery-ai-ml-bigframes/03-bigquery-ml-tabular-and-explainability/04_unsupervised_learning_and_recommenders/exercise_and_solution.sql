-- ============================================================================
-- Exercise 03.4: Dimensionality Reduction with BigQuery ML PCA
-- ============================================================================
-- TASK:
-- Create a `PCA` model (`MODEL_TYPE = 'PCA'`, `num_principal_components = 2`,
-- `scale_features = TRUE`) named `bq_ai_workshop.product_pca_2d` over `retail_price`,
-- `cost`, and `department`, and project 10 products onto the 2 principal components
-- using `ML.PREDICT`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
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
