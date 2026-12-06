-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.4 Solution SQL: Additive Iceberg schema evolution + BigLake Object Table audit
-- strictly co-located in `${BQ_REGION}` (`us-central1`).

ALTER TABLE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_telemetry_iceberg`
ADD COLUMN IF NOT EXISTS service_region STRING;

SELECT
  content_type,
  COUNT(*) AS file_count,
  ROUND(SUM(size) / 1048576.0, 2) AS total_mib,
  MAX(updated) AS latest_updated_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.obj_warehouse_docs`
WHERE size > 0
GROUP BY content_type
ORDER BY total_mib DESC
LIMIT 20;
