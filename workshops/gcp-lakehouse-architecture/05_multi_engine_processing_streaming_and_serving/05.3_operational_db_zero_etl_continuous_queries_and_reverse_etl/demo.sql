-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.3 [LIVE-CORE] — Continuous Query Stream Shaping, Remote Model & Reverse ETL Payloads.
-- Writable location: ${BQ_REGION} (default: us-central1).
-- All statements reference co-located seeded us-central1 workshop tables and canonical gemini-3.8-flash.

-- 1. Preview continuous-query-compatible incremental arrivals via APPENDS()
SELECT
  o.order_id,
  o.customer_id,
  o.region,
  o.status,
  o.total_usd,
  o._CHANGE_TYPE AS change_type,
  o._CHANGE_TIMESTAMP AS change_ts
FROM APPENDS(
  TABLE `${PROJECT_ID}.lakehouse_bronze.orders_raw`,
  TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR),
  CURRENT_TIMESTAMP()
) AS o
WHERE o.total_usd >= NUMERIC '100.00'
ORDER BY o.total_usd DESC
LIMIT 25;

-- 2. Register canonical Gemini 3.8 Flash remote model for Continuous Query inline enrichment
CREATE MODEL IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.gemini_flash_enrich`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
);

-- 3. Reverse ETL Payload Shaping: Pub/Sub JSON event & Bigtable rowkey projection (zero raw PII)
SELECT
  CONCAT(c.region, '#', c.customer_id, '#', o.order_id) AS bigtable_rowkey,
  o.order_id,
  c.customer_id,
  c.tier AS customer_tier,
  o.region,
  o.total_usd,
  CASE
    WHEN o.total_usd >= NUMERIC '300.00' AND c.tier = 'ENTERPRISE' THEN 'P1_VIP'
    WHEN o.total_usd >= NUMERIC '200.00' THEN 'P2_PRIORITY'
    ELSE 'P3_STANDARD'
  END AS dispatch_priority,
  TO_JSON_STRING(
    STRUCT(
      o.order_id,
      c.customer_id,
      c.tier AS customer_tier,
      o.region,
      o.status,
      CAST(o.total_usd AS FLOAT64) AS total_usd,
      o.order_ts
    )
  ) AS pubsub_message_json
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status IN ('COMPLETED', 'SHIPPED')
ORDER BY o.total_usd DESC
LIMIT 50;
