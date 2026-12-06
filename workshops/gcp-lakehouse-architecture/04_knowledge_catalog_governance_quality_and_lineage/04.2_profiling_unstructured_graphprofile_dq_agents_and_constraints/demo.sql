-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.2 [LIVE-CORE]: Data Quality Audit Table, Hive-Partitioned Metadata Export
-- External Table (`export-metadata` JSONL), and Multi-Dimension DQ Assertions in `us-central1`.

-- 1. Central Auto Data Quality audit destination table (for DataQualitySpec bigquery_export)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.dq_scan_audit_results` (
  scan_id STRING NOT NULL,
  table_fqn STRING NOT NULL,
  dimension STRING NOT NULL,
  rule_name STRING NOT NULL,
  rows_evaluated INT64 NOT NULL,
  rows_passed INT64 NOT NULL,
  pass_ratio FLOAT64 NOT NULL,
  passed BOOL NOT NULL,
  evaluated_ts TIMESTAMP NOT NULL
)
PARTITION BY DATE(evaluated_ts)
CLUSTER BY table_fqn, dimension
OPTIONS (
  description = 'Centralized Policy-as-Code Auto Data Quality rule audit results (us-central1)'
);

-- 2. Hive-partitioned BigLake external table reading Knowledge Catalog export-metadata JSONL files
--    (year=YYYY/month=MM/day=DD/.../1.jsonl, up to 1,000,000 entries per shard, same VPC-SC perimeter)
CREATE EXTERNAL TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.kc_metadata_export_ext` (
  entry JSON,
  aspect_keys ARRAY<STRING>
)
WITH PARTITION COLUMNS (
  year INT64,
  month INT64,
  day INT64
)
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'JSON',
  uris = ['gs://${GCS_BUCKET}/governance/metadata-exports/*'],
  hive_partition_uri_prefix = 'gs://${GCS_BUCKET}/governance/metadata-exports',
  require_hive_partition_filter = true
);

-- 3. Deterministic SQL assertions mirroring DataQualitySpec rules on lakehouse_bronze.orders_raw
WITH base AS (
  SELECT
    order_id,
    customer_id,
    region,
    status,
    total_usd
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
),
dup_keys AS (
  SELECT order_id
  FROM base
  GROUP BY order_id
  HAVING COUNT(*) > 1
)
SELECT
  'COMPLETENESS' AS dimension,
  'order_id_non_null' AS rule_name,
  COUNT(*) AS rows_evaluated,
  COUNTIF(order_id IS NOT NULL AND TRIM(order_id) != '') AS rows_passed,
  ROUND(SAFE_DIVIDE(COUNTIF(order_id IS NOT NULL AND TRIM(order_id) != ''), COUNT(*)), 4) AS pass_ratio
FROM base
UNION ALL
SELECT
  'VALIDITY' AS dimension,
  'total_usd_positive' AS rule_name,
  COUNT(*) AS rows_evaluated,
  COUNTIF(total_usd > 0) AS rows_passed,
  ROUND(SAFE_DIVIDE(COUNTIF(total_usd > 0), COUNT(*)), 4) AS pass_ratio
FROM base
UNION ALL
SELECT
  'VALIDITY' AS dimension,
  'status_in_allowed_set' AS rule_name,
  COUNT(*) AS rows_evaluated,
  COUNTIF(status IN ('PENDING', 'SHIPPED', 'COMPLETED', 'CANCELLED', 'REFUNDED')) AS rows_passed,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(status IN ('PENDING', 'SHIPPED', 'COMPLETED', 'CANCELLED', 'REFUNDED')),
      COUNT(*)
    ),
    4
  ) AS pass_ratio
FROM base
UNION ALL
SELECT
  'UNIQUENESS' AS dimension,
  'order_id_unique' AS rule_name,
  (SELECT COUNT(*) FROM base) AS rows_evaluated,
  (SELECT COUNT(*) FROM base) - (SELECT COUNT(*) FROM dup_keys) AS rows_passed,
  ROUND(
    SAFE_DIVIDE(
      (SELECT COUNT(*) FROM base) - (SELECT COUNT(*) FROM dup_keys),
      (SELECT COUNT(*) FROM base)
    ),
    4
  ) AS pass_ratio
ORDER BY dimension, rule_name;
