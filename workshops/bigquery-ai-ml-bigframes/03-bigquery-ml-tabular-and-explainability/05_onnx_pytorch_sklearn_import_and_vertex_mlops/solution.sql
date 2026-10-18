-- ============================================================================
-- Reference Solution (05_onnx_pytorch_sklearn_import_and_vertex_mlops)
-- ============================================================================
-- ============================================================================
ALTER MODEL IF EXISTS `bq_ai_workshop.product_price_tier_kmeans`
SET OPTIONS (
  description = 'Quarterly K-Means++ Merchandising Segmentation',
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 90 DAY)
);

SELECT model_name, model_type, creation_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.MODELS`
WHERE model_name = 'product_price_tier_kmeans';
