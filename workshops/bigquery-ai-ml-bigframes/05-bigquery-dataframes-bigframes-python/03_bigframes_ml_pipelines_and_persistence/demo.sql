-- ============================================================================
-- Sub-Module 05.3: Underlying BQML DDL Executed by `bigframes.ml` Estimators
-- ============================================================================

-- When `bml.cluster.KMeans(n_clusters=4).fit(X)` and `model.to_gbq(...)` are called
-- in Python, BigFrames compiles and persists the model in BigQuery:

CREATE OR REPLACE MODEL `bq_ai_workshop.bf_persisted_kmeans`
OPTIONS (
  model_type = 'KMEANS',
  num_clusters = 4
) AS
SELECT retail_price, cost
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0 AND cost > 0;
