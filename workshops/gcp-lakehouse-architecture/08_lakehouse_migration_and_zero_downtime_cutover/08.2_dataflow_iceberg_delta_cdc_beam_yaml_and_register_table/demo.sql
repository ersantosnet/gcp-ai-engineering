-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.2 [LIVE-OPT-IN] — Break-It #13 Target Lakehouse Iceberg Table, Watermark State &
-- Manual Pre-CDC Schema Evolution DDL.
-- Writable region: ${BQ_REGION} (default: us-central1).

-- 1. Four-part P.C.N.T target table populated by IcebergAddFiles / ICEBERG_CDC / DELTA_LAKE_CDC
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_migrated_orders` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  status STRING NOT NULL,
  total_usd FLOAT64 NOT NULL,
  order_date DATE NOT NULL
)
OPTIONS (
  description = 'Migrated Lakehouse Iceberg REST table (merge-on-read equality_columns = order_id)'
);

-- 2. CDC batch watermark & schema-fingerprint control table for scheduled DELTA_LAKE_CDC jobs
--    (Dataflow DELTA_LAKE_CDC runs in batch mode only and reads staged gs:// Delta CDF versions.)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks` (
  pipeline_name STRING NOT NULL,
  connector_type STRING NOT NULL,
  source_uri STRING NOT NULL,
  last_committed_version INT64 NOT NULL,
  schema_sha256 STRING NOT NULL,
  status STRING NOT NULL,
  updated_ts TIMESTAMP NOT NULL
)
CLUSTER BY pipeline_name, connector_type
OPTIONS (
  description = 'Tracks watermark versions and schema hashes for manual schema-gate enforcement'
);

-- 3. Record baseline version 41 watermark (staged gs:// path, never s3://)
INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
  (pipeline_name, connector_type, source_uri, last_committed_version, schema_sha256, status, updated_ts)
VALUES
  (
    'orders-delta-cdc-08-2',
    'DELTA_LAKE_CDC',
    'gs://${GCS_BUCKET}/staging/delta/orders',
    41,
    'sha256-v41-baseline-6cols',
    'READY',
    TIMESTAMP '2026-06-10 00:00:00+00'
  );

-- 4. Inspect latest committed CDC watermark per pipeline before scheduling the next batch window
SELECT
  pipeline_name,
  connector_type,
  source_uri,
  last_committed_version,
  schema_sha256,
  status,
  updated_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
QUALIFY ROW_NUMBER() OVER (PARTITION BY pipeline_name ORDER BY updated_ts DESC) = 1
ORDER BY pipeline_name;
