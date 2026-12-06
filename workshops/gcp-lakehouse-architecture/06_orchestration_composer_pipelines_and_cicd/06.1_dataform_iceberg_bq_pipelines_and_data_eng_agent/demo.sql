-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 06.1 (LIVE-CORE): Compiled GoogleSQL equivalent of the Dataform Core 3.0
-- Bronze -> Silver (BigQuery Managed Apache Iceberg) -> Assertion Gate -> Gold pipeline.
-- All writable objects are co-located in ${BQ_REGION} (default: us-central1).

-- 1. Ensure Silver BigQuery Managed Apache Iceberg target exists in us-central1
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
  description = 'Lesson 06.1 Silver incremental Apache Iceberg table managed via Dataform Core 3.0'
);

-- 2. Incremental deduplicated MERGE (mirrors Dataform uniqueKey + updatePartitionFilter)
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

-- 3. Assertion query preview (returns zero rows when Silver invariants hold)
SELECT
  order_id,
  status,
  total_usd,
  item_count,
  order_date
FROM `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg`
WHERE order_id IS NULL
  OR total_usd IS NULL
  OR total_usd < 0
  OR status NOT IN ('PENDING', 'COMPLETED', 'SHIPPED', 'REFUNDED')
  OR item_count < 1
LIMIT 50;

-- 4. Read-only Gold aggregation preview (co-located in us-central1)
SELECT
  order_date,
  region,
  channel,
  COUNT(DISTINCT order_id) AS order_count,
  ROUND(SUM(CASE WHEN status IN ('COMPLETED', 'SHIPPED') THEN total_usd ELSE 0 END), 2) AS net_revenue_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.df_silver_orders_iceberg`
GROUP BY order_date, region, channel
ORDER BY order_date DESC, region, channel
LIMIT 25;
