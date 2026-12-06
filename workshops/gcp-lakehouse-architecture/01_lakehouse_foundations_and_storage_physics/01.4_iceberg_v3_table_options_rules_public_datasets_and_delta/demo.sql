-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.4 Demo SQL (co-located in `${BQ_REGION}` / `us-central1`):
-- 1. Create a 4-part Lakehouse Iceberg REST table with nested namespace layout
-- 2. Evolve schema cleanly with ALTER TABLE ADD COLUMN (additive metadata-only evolution)
-- 3. Configure read-only Delta Lake external table (compatible with Delta 4.0 UniForm)
-- 4. Configure & query a BigLake Object Table over unstructured GCS blobs

-- 1. Create 4-part P.C.N.T Iceberg table (table-rules nest location under parent namespace + random suffix)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_telemetry_iceberg` (
  event_id STRING,
  device_id STRING,
  facility STRING,
  temperature_c FLOAT64,
  event_date DATE
)
OPTIONS (
  description = 'Iceberg REST table configured for automated table management (ZSTD 256 MB)'
);

-- 2. Additive schema evolution (no Parquet rewrite required in Apache Iceberg)
ALTER TABLE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_telemetry_iceberg`
ADD COLUMN IF NOT EXISTS payload_json JSON;

-- 3. Read-only Delta Lake external table in us-central1 (supports Delta tables & UniForm Parquet)
CREATE EXTERNAL TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.ext_delta_orders`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'DELTA_LAKE',
  uris = ['gs://${GCS_BUCKET}/bronze/delta_orders']
);

-- 4. BigLake Object Table indexing unstructured media metadata in Cloud Storage
CREATE EXTERNAL TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.obj_warehouse_docs`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/bronze/documents/*']
);

-- Summarize Object Table inventory by content_type without reading file bytes
SELECT
  content_type,
  COUNT(*) AS file_count,
  ROUND(SUM(size) / 1048576.0, 2) AS total_mib
FROM `${PROJECT_ID}.${BQ_DATASET}.obj_warehouse_docs`
GROUP BY content_type
ORDER BY total_mib DESC
LIMIT 20;
