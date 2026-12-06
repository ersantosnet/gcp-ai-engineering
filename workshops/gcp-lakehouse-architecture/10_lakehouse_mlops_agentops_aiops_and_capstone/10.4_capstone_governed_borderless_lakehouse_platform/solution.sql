-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.4 Capstone Solution [LIVE-CORE]: Governed 4-part P.C.N.T Gold revenue share SQL.

WITH channel_rollup AS (
  SELECT
    region,
    channel,
    COUNT(*) AS order_count,
    SUM(total_usd) AS gross_revenue_usd,
    AVG(total_usd) AS avg_order_usd
  FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
  GROUP BY region, channel
)
SELECT
  region,
  channel,
  order_count,
  ROUND(gross_revenue_usd, 2) AS gross_revenue_usd,
  ROUND(avg_order_usd, 2) AS avg_order_usd,
  ROUND(
    SAFE_DIVIDE(gross_revenue_usd, SUM(gross_revenue_usd) OVER ()) * 100.0,
    2
  ) AS revenue_share_pct
FROM channel_rollup
ORDER BY gross_revenue_usd DESC, region ASC
LIMIT 25;
