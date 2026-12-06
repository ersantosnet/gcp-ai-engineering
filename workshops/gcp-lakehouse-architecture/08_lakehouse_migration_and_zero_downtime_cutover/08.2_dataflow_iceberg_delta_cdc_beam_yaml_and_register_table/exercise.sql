-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.2 [LIVE-OPT-IN] — Exercise SQL Stub (Break-It #13 Manual Schema Evolution Gate).
-- TODO:
-- 1. Neither ICEBERG_CDC nor DELTA_LAKE_CDC auto-evolves target schemas.
--    Write an idempotent ALTER TABLE statement adding `discount_usd FLOAT64` and
--    `source_commit_version INT64` to `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.silver_migrated_orders`.
-- 2. Record the approved version 42 schema hash in `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
--    (see `solution.sql`).

SELECT
  pipeline_name,
  last_committed_version,
  schema_sha256,
  status
FROM `${PROJECT_ID}.${BQ_DATASET}.migration_cdc_watermarks`
WHERE pipeline_name = 'orders-delta-cdc-08-2';
