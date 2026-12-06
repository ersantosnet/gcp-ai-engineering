-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.2 [LIVE-OPT-IN] — Pub/Sub CDC Target, Datastream blmtConfig Dedup & CHANGE HISTORY.
-- Writable region: ${BQ_REGION} (default: us-central1).

-- 1. Primary-keyed BigQuery Managed Apache Iceberg table for Pub/Sub bigquery_config CDC
--    (Stores Parquet in customer-owned GCS bucket; supports _CHANGE_TYPE = UPSERT | DELETE)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.managed_iceberg_orders_cdc` (
  order_id STRING NOT NULL,
  customer_id STRING,
  region STRING,
  status STRING,
  total_usd FLOAT64,
  order_date DATE,
  PRIMARY KEY (order_id) NOT ENFORCED
)
CLUSTER BY region, status
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://${GCS_BUCKET}/bronze/managed_iceberg_orders_cdc',
  max_staleness = INTERVAL 15 MINUTE
);

-- 2. Break-It #9a Remediation: Datastream blmtConfig lands APPEND-ONLY rows in same-region GCS.
--    Deduplicate latest row per primary key into a clean Silver view while filtering deletes.
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_bronze.datastream_orders_append` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  status STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  datastream_is_deleted BOOL NOT NULL,
  datastream_source_ts TIMESTAMP NOT NULL,
  datastream_uuid STRING NOT NULL
)
PARTITION BY DATE(datastream_source_ts)
CLUSTER BY order_id, region
OPTIONS (
  description = 'Append-only Datastream blmtConfig landing schema (same-region us-central1)'
);

CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_silver.orders_cdc_latest_v` AS
SELECT
  order_id,
  customer_id,
  region,
  status,
  total_usd,
  datastream_source_ts AS last_updated_ts
FROM `${PROJECT_ID}.lakehouse_bronze.datastream_orders_append`
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY order_id
  ORDER BY datastream_source_ts DESC, datastream_uuid DESC
) = 1
  AND datastream_is_deleted = FALSE;

-- 3. BigQuery CHANGE HISTORY: Read incremental appended rows over the last 24 hours
SELECT
  order_id,
  region,
  status,
  total_usd,
  _CHANGE_TYPE AS change_type,
  _CHANGE_TIMESTAMP AS change_ts
FROM APPENDS(
  TABLE `${PROJECT_ID}.lakehouse_bronze.orders_raw`,
  TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR),
  CURRENT_TIMESTAMP()
)
ORDER BY change_ts DESC
LIMIT 50;

-- 4. BigQuery CHANGE HISTORY: Enable change history (prerequisite for CHANGES(), which tracks
--    full INSERT / UPDATE / DELETE deltas; APPENDS() works without this option)
ALTER TABLE `${PROJECT_ID}.lakehouse_silver.finance_ledger`
SET OPTIONS (
  enable_change_history = true
);

SELECT
  entry_id,
  account_code,
  amount_usd,
  _CHANGE_TYPE AS change_type,
  _CHANGE_TIMESTAMP AS change_ts
FROM CHANGES(
  TABLE `${PROJECT_ID}.lakehouse_silver.finance_ledger`,
  TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR),
  CURRENT_TIMESTAMP()
)
ORDER BY change_ts DESC
LIMIT 50;
