-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.1 [LIVE-CORE] — Reference Solution SQL (Partition-Level Composite Parity + Diff PKs).
-- Writable region: ${BQ_REGION} (default: us-central1).

WITH src AS (
  SELECT
    DATE(order_ts, 'UTC') AS order_date,
    order_id,
    CAST(total_usd AS NUMERIC) AS total_usd,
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
tgt AS (
  SELECT
    order_date,
    order_id,
    CAST(total_usd AS NUMERIC) AS total_usd,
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
src_part AS (
  SELECT
    order_date,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_pks,
    SUM(total_usd) AS sum_usd,
    BIT_XOR(row_hash) AS xor_hash,
    SUM(CAST(row_hash AS BIGNUMERIC)) AS sum_hash
  FROM src
  GROUP BY order_date
),
tgt_part AS (
  SELECT
    order_date,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_pks,
    SUM(total_usd) AS sum_usd,
    BIT_XOR(row_hash) AS xor_hash,
    SUM(CAST(row_hash AS BIGNUMERIC)) AS sum_hash
  FROM tgt
  GROUP BY order_date
)
SELECT
  COALESCE(s.order_date, t.order_date) AS order_date,
  COALESCE(s.row_count, 0) AS source_rows,
  COALESCE(t.row_count, 0) AS target_rows,
  COALESCE(s.sum_usd, NUMERIC '0') - COALESCE(t.sum_usd, NUMERIC '0') AS usd_delta,
  (
    COALESCE(s.row_count, -1) = COALESCE(t.row_count, -2)
    AND COALESCE(s.distinct_pks, -1) = COALESCE(t.distinct_pks, -2)
    AND COALESCE(s.sum_usd, NUMERIC '0') = COALESCE(t.sum_usd, NUMERIC '0')
    AND COALESCE(s.xor_hash, 0) = COALESCE(t.xor_hash, 0)
    AND COALESCE(s.sum_hash, BIGNUMERIC '0') = COALESCE(t.sum_hash, BIGNUMERIC '0')
  ) AS partition_parity_pass
FROM src_part AS s
FULL OUTER JOIN tgt_part AS t
  ON s.order_date = t.order_date
ORDER BY order_date;
