-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.1 [LIVE-CORE] — Exercise SQL Stub (Partition-Level Parity & Diff PKs).
-- TODO:
-- 1. Add BIT_XOR(row_hash) and SUM(CAST(row_hash AS BIGNUMERIC)) per `order_date` partition
--    so duplicate rows cannot cancel out under pure XOR.
-- 2. Compare `lakehouse_bronze.orders_raw` against `${BQ_DATASET}.gold_orders` in a single pass
--    and flag `partition_parity_pass` (see `solution.sql`).

SELECT
  DATE(order_ts, 'UTC') AS order_date,
  COUNT(*) AS source_rows,
  SUM(total_usd) AS source_sum_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
GROUP BY order_date
ORDER BY order_date;
