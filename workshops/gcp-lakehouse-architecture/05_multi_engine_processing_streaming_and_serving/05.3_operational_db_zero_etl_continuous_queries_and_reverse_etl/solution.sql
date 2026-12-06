-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.3 [LIVE-CORE] — Reference Solution SQL (Reverse ETL Customer Profile Feature Row).
-- Writable region: ${BQ_REGION} (default: us-central1). Excludes synthetic_email (data minimization).

WITH customer_rollup AS (
  SELECT
    c.customer_id,
    c.region,
    c.tier,
    COUNT(o.order_id) AS lifetime_orders,
    ROUND(COALESCE(SUM(o.total_usd), NUMERIC '0'), 2) AS lifetime_spend_usd,
    MAX(o.order_ts) AS last_order_ts
  FROM `${PROJECT_ID}.lakehouse_silver.customers` AS c
  LEFT JOIN `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
    ON c.customer_id = o.customer_id
    AND o.status IN ('COMPLETED', 'SHIPPED')
  GROUP BY c.customer_id, c.region, c.tier
)
SELECT
  CONCAT(region, '#', customer_id) AS bigtable_rowkey,
  customer_id,
  region,
  tier,
  lifetime_orders,
  lifetime_spend_usd,
  last_order_ts,
  TO_JSON_STRING(
    STRUCT(
      customer_id,
      region,
      tier,
      lifetime_orders,
      CAST(lifetime_spend_usd AS FLOAT64) AS lifetime_spend_usd,
      last_order_ts
    )
  ) AS pubsub_payload
FROM customer_rollup
ORDER BY lifetime_spend_usd DESC
LIMIT 50;
