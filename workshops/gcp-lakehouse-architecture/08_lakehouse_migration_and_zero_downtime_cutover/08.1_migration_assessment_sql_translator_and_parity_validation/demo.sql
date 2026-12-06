-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.1 [LIVE-CORE] — Four-Tier Single-Pass Migration Parity Validation.
-- Writable region: ${BQ_REGION} (default: us-central1).
-- Billing note: Combines Tier 2 (counts), Tier 3 (fixed-scale UTC aggregates), and Tier 4
-- (BIT_XOR + SUM composite FARM_FINGERPRINT) in ONE scan per table to honor BigQuery's
-- 10 MiB per-referenced-table minimum billing floor.

-- 1. Tier 1: Schema & Metadata Parity (column names, canonical types, nullability)
WITH source_schema AS (
  SELECT
    column_name,
    data_type,
    is_nullable
  FROM `${PROJECT_ID}.lakehouse_bronze.INFORMATION_SCHEMA.COLUMNS`
  WHERE table_name = 'orders_raw'
    AND column_name IN ('order_id', 'customer_id', 'region', 'total_usd')
),
target_schema AS (
  SELECT
    column_name,
    data_type,
    is_nullable
  FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMNS`
  WHERE table_name = 'gold_orders'
    AND column_name IN ('order_id', 'customer_id', 'region', 'total_usd')
)
SELECT
  COALESCE(s.column_name, t.column_name) AS column_name,
  s.data_type AS source_type,
  t.data_type AS target_type,
  s.is_nullable AS source_nullable,
  t.is_nullable AS target_nullable,
  (
    s.column_name IS NOT NULL
    AND t.column_name IS NOT NULL
    AND s.data_type = t.data_type
    AND s.is_nullable = t.is_nullable
  ) AS schema_match
FROM source_schema AS s
FULL OUTER JOIN target_schema AS t
  ON s.column_name = t.column_name
ORDER BY column_name;

-- 2. Tiers 2–4: Single-Pass Volume, Aggregate & Composite Order-Independent Hash Parity
--    Pairs BIT_XOR(h) with COUNT(*) and SUM(CAST(h AS BIGNUMERIC)) so duplicate rows
--    cannot silently cancel each other (h XOR h = 0).
WITH source_canonical AS (
  SELECT
    order_id,
    region,
    CAST(total_usd AS NUMERIC) AS total_usd,
    DATE(order_ts, 'UTC') AS order_date,
    FARM_FINGERPRINT(
      TO_JSON_STRING(
        STRUCT(
          order_id,
          customer_id,
          region,
          FORMAT('%.2f', CAST(total_usd AS NUMERIC)) AS total_usd_str,
          FORMAT_DATE('%Y-%m-%d', DATE(order_ts, 'UTC')) AS order_date_str
        )
      )
    ) AS row_hash
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
),
target_canonical AS (
  SELECT
    order_id,
    region,
    CAST(total_usd AS NUMERIC) AS total_usd,
    order_date,
    FARM_FINGERPRINT(
      TO_JSON_STRING(
        STRUCT(
          order_id,
          customer_id,
          region,
          FORMAT('%.2f', CAST(total_usd AS NUMERIC)) AS total_usd_str,
          FORMAT_DATE('%Y-%m-%d', order_date) AS order_date_str
        )
      )
    ) AS row_hash
  FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
),
source_summary AS (
  SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_pk_count,
    COUNTIF(region IS NULL) AS null_region_count,
    SUM(total_usd) AS sum_total_usd,
    MIN(order_date) AS min_order_date,
    MAX(order_date) AS max_order_date,
    BIT_XOR(row_hash) AS xor_fingerprint,
    SUM(CAST(row_hash AS BIGNUMERIC)) AS sum_fingerprint
  FROM source_canonical
),
target_summary AS (
  SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_pk_count,
    COUNTIF(region IS NULL) AS null_region_count,
    SUM(total_usd) AS sum_total_usd,
    MIN(order_date) AS min_order_date,
    MAX(order_date) AS max_order_date,
    BIT_XOR(row_hash) AS xor_fingerprint,
    SUM(CAST(row_hash AS BIGNUMERIC)) AS sum_fingerprint
  FROM target_canonical
)
SELECT
  s.row_count AS source_rows,
  t.row_count AS target_rows,
  s.distinct_pk_count AS source_distinct_pks,
  t.distinct_pk_count AS target_distinct_pks,
  s.sum_total_usd AS source_sum_usd,
  t.sum_total_usd AS target_sum_usd,
  COALESCE(s.sum_total_usd, NUMERIC '0') - COALESCE(t.sum_total_usd, NUMERIC '0') AS usd_delta,
  s.xor_fingerprint = t.xor_fingerprint AS xor_match,
  s.sum_fingerprint = t.sum_fingerprint AS sum_hash_match,
  (
    s.row_count = t.row_count
    AND s.distinct_pk_count = t.distinct_pk_count
    AND COALESCE(s.sum_total_usd, NUMERIC '0') = COALESCE(t.sum_total_usd, NUMERIC '0')
    AND COALESCE(s.xor_fingerprint, 0) = COALESCE(t.xor_fingerprint, 0)
    AND COALESCE(s.sum_fingerprint, BIGNUMERIC '0') = COALESCE(t.sum_fingerprint, BIGNUMERIC '0')
  ) AS full_parity_pass
FROM source_summary AS s
CROSS JOIN target_summary AS t;
