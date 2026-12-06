-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 06.1 Reference Solution SQL (LIVE-CORE).
-- Implements partition-pruned incremental MERGE into BigQuery Managed Apache Iceberg,
-- a fail-closed zero-row blocking assertion (remediating Break-It #10), and a partitioned
-- Gold serving table plus read validation against the 4-part P.C.N.T Lakehouse catalog.

-- 1. Create Silver BigQuery Managed Apache Iceberg table in us-central1
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg` (
  order_id STRING,
  customer_id STRING,
  region STRING,
  channel STRING,
  status STRING,
  total_usd FLOAT64,
  order_ts TIMESTAMP,
  order_date DATE,
  promo_code STRING,
  item_count INT64,
  curated_at_ts TIMESTAMP
)
CLUSTER BY order_date, region, status
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://${GCS_BUCKET}/silver/dataform_iceberg/silver_orders',
  description = 'Silver deduplicated orders in BigQuery Managed Apache Iceberg (us-central1)'
);

-- 2. Partition-pruned incremental MERGE matching Dataform uniqueKey + updatePartitionFilter
MERGE `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg` AS target
USING (
  SELECT
    TRIM(order_id) AS order_id,
    TRIM(customer_id) AS customer_id,
    LOWER(TRIM(region)) AS region,
    LOWER(TRIM(channel)) AS channel,
    UPPER(TRIM(status)) AS status,
    CAST(total_usd AS FLOAT64) AS total_usd,
    order_ts,
    DATE(order_ts, 'UTC') AS order_date,
    COALESCE(JSON_VALUE(payload_json, '$.promo'), 'NONE') AS promo_code,
    COALESCE(SAFE_CAST(JSON_VALUE(payload_json, '$.items') AS INT64), 1) AS item_count,
    CURRENT_TIMESTAMP() AS curated_at_ts
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  WHERE order_id IS NOT NULL
    AND DATE(order_ts, 'UTC') >= DATE_SUB(CURRENT_DATE('UTC'), INTERVAL 3 DAY)
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_ts DESC) = 1
) AS src
ON target.order_id = src.order_id
  AND target.order_date >= DATE_SUB(CURRENT_DATE('UTC'), INTERVAL 3 DAY)
WHEN MATCHED THEN
  UPDATE SET
    customer_id = src.customer_id,
    region = src.region,
    channel = src.channel,
    status = src.status,
    total_usd = src.total_usd,
    order_ts = src.order_ts,
    order_date = src.order_date,
    promo_code = src.promo_code,
    item_count = src.item_count,
    curated_at_ts = src.curated_at_ts
WHEN NOT MATCHED THEN
  INSERT (
    order_id, customer_id, region, channel, status,
    total_usd, order_ts, order_date, promo_code, item_count, curated_at_ts
  )
  VALUES (
    src.order_id, src.customer_id, src.region, src.channel, src.status,
    src.total_usd, src.order_ts, src.order_date, src.promo_code, src.item_count, src.curated_at_ts
  );

-- 3. Blocking assertion check: raises a runtime ERROR if any Silver contract violation exists
SELECT
  IF(
    COUNT(*) > 0,
    ERROR(CONCAT('Blocking assertion assert_orders_valid failed with ', CAST(COUNT(*) AS STRING), ' invalid rows')),
    'PASS: 0 assertion violations'
  ) AS assertion_status
FROM `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg`
WHERE order_id IS NULL
  OR LENGTH(TRIM(order_id)) = 0
  OR total_usd IS NULL
  OR total_usd < 0
  OR total_usd > 1000000
  OR status NOT IN ('PENDING', 'COMPLETED', 'SHIPPED', 'REFUNDED')
  OR item_count IS NULL
  OR item_count < 1
  OR order_date > DATE_ADD(CURRENT_DATE('UTC'), INTERVAL 1 DAY);

-- 4. Materialize partitioned native BigQuery Gold daily revenue table (runs only after Step 3 passes)
CREATE OR REPLACE TABLE `${PROJECT_ID}.lakehouse_gold.gold_daily_revenue`
PARTITION BY order_date
CLUSTER BY region, channel
OPTIONS (
  description = 'Quality-gated Gold daily revenue published after blocking Dataform assertions pass'
) AS
SELECT
  order_date,
  region,
  channel,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT customer_id) AS active_customers,
  ROUND(SUM(CASE WHEN status IN ('COMPLETED', 'SHIPPED') THEN total_usd ELSE 0 END), 2) AS net_revenue_usd,
  ROUND(SUM(CASE WHEN status = 'REFUNDED' THEN total_usd ELSE 0 END), 2) AS refunded_usd,
  SUM(item_count) AS total_items,
  CURRENT_TIMESTAMP() AS published_at_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg`
GROUP BY order_date, region, channel;

-- 5. Verify 4-part P.C.N.T Lakehouse Iceberg REST Gold table parity in us-central1
SELECT
  region,
  COUNT(*) AS catalog_order_count,
  ROUND(SUM(total_usd), 2) AS catalog_total_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
GROUP BY region
ORDER BY region
LIMIT 25;
