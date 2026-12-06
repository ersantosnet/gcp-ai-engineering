-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.2 [LIVE-OPT-IN] — Reference Solution SQL (Break-It #13 Remediation).
-- Apply explicit target schema evolution BEFORE resuming Dataflow ICEBERG_CDC or DELTA_LAKE_CDC.

-- 1. Manually add newly introduced upstream columns prior to launching version 42 batch CDC
ALTER TABLE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_migrated_orders`
  ADD COLUMN IF NOT EXISTS discount_usd FLOAT64,
  ADD COLUMN IF NOT EXISTS source_commit_version INT64;

-- 2. Advance approved schema hash in the watermark control table after DDL verification
INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
  (pipeline_name, connector_type, source_uri, last_committed_version, schema_sha256, status, updated_ts)
VALUES
  (
    'orders-delta-cdc-08-2',
    'DELTA_LAKE_CDC',
    'gs://${GCS_BUCKET}/staging/delta/orders',
    42,
    'sha256-v42-evolved-8cols',
    'SCHEMA_APPROVED',
    TIMESTAMP '2026-06-10 01:00:00+00'
  );

-- 3. Confirm latest gate state permits resuming Dataflow batch CDC from version 42
SELECT
  pipeline_name,
  source_uri,
  last_committed_version,
  schema_sha256,
  status,
  STARTS_WITH(source_uri, 'gs://') AS is_gcs_staged
FROM `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
WHERE pipeline_name = 'orders-delta-cdc-08-2'
QUALIFY ROW_NUMBER() OVER (PARTITION BY pipeline_name ORDER BY updated_ts DESC) = 1;
