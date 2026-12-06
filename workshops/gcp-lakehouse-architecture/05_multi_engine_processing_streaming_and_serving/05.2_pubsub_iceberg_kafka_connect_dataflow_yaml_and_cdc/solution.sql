-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.2 [LIVE-OPT-IN] — Reference Solution SQL (Break-It #9a Silver CDC & APPENDS).
-- Writable region: ${BQ_REGION} (default: us-central1).

-- 1. Deduplicate Datastream blmtConfig append-only rows (latest active state per order_id)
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
  AND datastream_is_deleted = FALSE
ORDER BY last_updated_ts DESC
LIMIT 100;

-- 2. Summarize incremental 1-hour Bronze arrivals via BigQuery CHANGE HISTORY APPENDS()
SELECT
  region,
  COUNT(*) AS appended_rows,
  ROUND(SUM(total_usd), 2) AS appended_revenue_usd,
  MAX(_CHANGE_TIMESTAMP) AS latest_change_ts
FROM APPENDS(
  TABLE `${PROJECT_ID}.lakehouse_bronze.orders_raw`,
  TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR),
  CURRENT_TIMESTAMP()
)
GROUP BY region
ORDER BY appended_revenue_usd DESC;
