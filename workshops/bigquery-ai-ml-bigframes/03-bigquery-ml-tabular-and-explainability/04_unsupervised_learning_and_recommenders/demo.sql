-- ============================================================================
-- Sub-Module 03.4: Unsupervised Learning (KMEANS, PCA, AUTOENCODER) & Recommenders
-- ============================================================================

-- 1. Train a K-Means++ Product Merchandising Segmentation Model
CREATE OR REPLACE MODEL `bq_ai_workshop.product_price_tier_kmeans`
OPTIONS (
  model_type = 'KMEANS',
  num_clusters = 4,
  kmeans_init_method = 'KMEANS++',
  standardize_features = TRUE
) AS
SELECT
  retail_price,
  cost,
  (retail_price - cost) / NULLIF(retail_price, 0) AS margin_ratio,
  department
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0 AND cost > 0;

-- 2. Evaluate Davies-Bouldin Index & Cluster Centroids
SELECT * FROM ML.EVALUATE(MODEL `bq_ai_workshop.product_price_tier_kmeans`);

SELECT centroid_id, feature, numerical_value, categorical_value
FROM ML.CENTROIDS(MODEL `bq_ai_workshop.product_price_tier_kmeans`)
ORDER BY centroid_id, feature;

-- 3. Assign Products to Clusters and Measure Distance to Nearest Centroid
SELECT
  product_id,
  product_name,
  centroid_id AS assigned_cluster,
  NEAREST_CENTROIDS_DISTANCE[OFFSET(0)].distance AS distance_to_centroid
FROM ML.PREDICT(
  MODEL `bq_ai_workshop.product_price_tier_kmeans`,
  (
    SELECT
      product_id,
      product_name,
      retail_price,
      cost,
      (retail_price - cost) / NULLIF(retail_price, 0) AS margin_ratio,
      department
    FROM `bq_ai_workshop.v_ecommerce_products`
    WHERE retail_price > 0 AND cost > 0
    LIMIT 15
  )
);
