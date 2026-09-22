-- ============================================================================
-- Exercise 03.5: Model Governance & Lifecycle Metadata Audit
-- ============================================================================
-- TASK:
-- Update the metadata (`ALTER MODEL ... SET OPTIONS`) on `bq_ai_workshop.product_price_tier_kmeans`
-- to set `expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 90 DAY)` and
-- `description = 'Quarterly K-Means++ Merchandising Segmentation'`, then verify via `INFORMATION_SCHEMA.MODELS`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
ALTER MODEL IF EXISTS `bq_ai_workshop.product_price_tier_kmeans`
SET OPTIONS (
  description = 'Quarterly K-Means++ Merchandising Segmentation',
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 90 DAY)
);

SELECT model_name, model_type, creation_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.MODELS`
WHERE model_name = 'product_price_tier_kmeans';
