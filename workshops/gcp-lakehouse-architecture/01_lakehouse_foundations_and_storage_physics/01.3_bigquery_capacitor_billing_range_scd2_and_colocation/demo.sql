-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.3 Demo SQL (strictly co-located in `${BQ_REGION}` / `us-central1`):
-- 1. Audit LOGICAL vs. PHYSICAL storage billing break-even via INFORMATION_SCHEMA.TABLE_STORAGE
-- 2. Temporal SCD Type 2 using native RANGE<DATE> (RANGE_INTERSECT & RANGE_SESSIONIZE)
-- 3. Uniform time-series normalization with GAP_FILL
-- 4. Guarded 4-part P.C.N.T Iceberg REST DML (INSERT / UPDATE) & query

-- 1. Formula #1 audit over live regional storage metadata (illustrative USD 0.02 vs 0.04/GiB-mo)
SELECT
  table_schema,
  ROUND(SUM(active_logical_bytes) / POW(1024, 3), 4) AS active_logical_gib,
  ROUND(SUM(active_physical_bytes) / POW(1024, 3), 4) AS active_physical_gib,
  ROUND(SUM(time_travel_physical_bytes) / POW(1024, 3), 4) AS time_travel_gib,
  ROUND(SUM(fail_safe_physical_bytes) / POW(1024, 3), 4) AS fail_safe_gib,
  ROUND(SAFE_DIVIDE(SUM(active_logical_bytes), NULLIF(SUM(active_physical_bytes), 0)), 2) AS compression_ratio,
  ROUND((SUM(active_logical_bytes) / POW(1024, 3)) * 0.02, 4) AS est_logical_active_usd,
  ROUND(
    ((SUM(active_physical_bytes) + SUM(time_travel_physical_bytes) + SUM(fail_safe_physical_bytes)) / POW(1024, 3)) * 0.04,
    4
  ) AS est_physical_active_usd
FROM `${PROJECT_ID}.region-${BQ_REGION}.INFORMATION_SCHEMA.TABLE_STORAGE`
WHERE table_schema IN ('lakehouse_bronze', 'lakehouse_silver', 'lakehouse_gold', '${BQ_DATASET}')
GROUP BY table_schema
ORDER BY table_schema;

-- 2. RANGE_INTERSECT across customer SCD2 validity windows and pricing contract periods
WITH pricing_contracts AS (
  SELECT
    'us-central1' AS region,
    'CONTRACT-2026-Q1' AS contract_id,
    0.10 AS discount_rate,
    RANGE(DATE '2025-11-01', DATE '2026-04-01') AS contract_period
  UNION ALL
  SELECT
    'us-east1',
    'CONTRACT-2026-H1',
    0.05,
    RANGE(DATE '2026-01-01', DATE '2026-07-01')
)
SELECT
  s.customer_id,
  s.tier,
  c.contract_id,
  c.discount_rate,
  RANGE_START(RANGE_INTERSECT(s.valid_period, c.contract_period)) AS effective_from,
  RANGE_END(RANGE_INTERSECT(s.valid_period, c.contract_period)) AS effective_to
FROM `${PROJECT_ID}.lakehouse_silver.customer_tier_scd2` AS s
INNER JOIN pricing_contracts AS c
  ON s.region = c.region
  AND RANGE_OVERLAPS(s.valid_period, c.contract_period)
ORDER BY s.customer_id, effective_from;

-- 3. RANGE_SESSIONIZE merging contiguous MEETS intervals into unified spans
SELECT
  customer_id,
  tier,
  session_range
FROM RANGE_SESSIONIZE(
  TABLE `${PROJECT_ID}.lakehouse_silver.customer_tier_scd2`,
  'valid_period',
  ['customer_id', 'tier'],
  'MEETS'
)
ORDER BY customer_id, RANGE_START(session_range);

-- 4. GAP_FILL normalizing sparse hourly telemetry with Last Observation Carried Forward (LOCF)
SELECT
  event_ts,
  device_id,
  temperature_c
FROM GAP_FILL(
  (
    SELECT
      TIMESTAMP '2026-06-01 00:00:00+00' AS event_ts,
      'SENS-001' AS device_id,
      56.4 AS temperature_c
    UNION ALL
    SELECT
      TIMESTAMP '2026-06-01 03:00:00+00',
      'SENS-001',
      61.2
  ),
  ts_column => 'event_ts',
  bucket_width => INTERVAL 1 HOUR,
  partitioning_columns => ['device_id'],
  value_columns => [('temperature_c', 'locf')]
)
ORDER BY device_id, event_ts;

-- 5. Regional 4-part P.C.N.T Iceberg REST DML (requires gcp.biglake.bigquery-dml.enabled='true')
INSERT INTO `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
  (order_id, customer_id, region, channel, total_usd, order_date)
VALUES
  ('ORD-010301', 'CUST-00001', 'us-central1', 'web', 199.95, DATE '2026-06-15');

UPDATE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
SET total_usd = 189.95
WHERE order_id = 'ORD-010301' AND region = 'us-central1';

SELECT order_id, region, total_usd, order_date
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE region = 'us-central1'
ORDER BY order_date DESC
LIMIT 10;
