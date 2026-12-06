-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 06.1 Exercise SQL Starter (syntactically valid for dry-run verification).
-- TODO 1: Add a 3-day incremental DATE(order_ts, 'UTC') lookback predicate and
--         deduplicate orders by order_id keeping the newest order_ts.
-- TODO 2: Extend the assertion query below to fail (return failing rows) on
--         negative total_usd, outliers > 1000000, invalid status, or item_count < 1.
-- TODO 3: Add a Gold aggregation query guarded by a blocking zero-row assertion check
--         (mirroring Dataform `dependOnDependencyAssertions: true`).

-- Starter Step 1: Preview Bronze orders (replace with partition-filtered incremental MERGE)
SELECT
  order_id,
  customer_id,
  region,
  status,
  CAST(total_usd AS FLOAT64) AS total_usd,
  DATE(order_ts, 'UTC') AS order_date
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE order_id IS NOT NULL
LIMIT 20;

-- Starter Step 2: Incomplete assertion query (add revenue cap, status enum, and item_count checks)
SELECT
  order_id,
  total_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE order_id IS NULL
LIMIT 20;
