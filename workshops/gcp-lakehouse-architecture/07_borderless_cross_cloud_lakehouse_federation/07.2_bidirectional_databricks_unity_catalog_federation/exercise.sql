-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.2 [LIVE-EXTERNAL] — Exercise SQL Stub (Federated Unity Catalog + GCP Join).
-- TODO:
--   1. Join `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` with
--      `${PROJECT_ID}.unity_federated_catalog.gold.customer_engagement_uniform` on `customer_id`.
--   2. Filter `order_date >= DATE '2026-10-01'` and `ev.engagement_score >= 0.5`.
--   3. Aggregate `order_count` and `ROUND(SUM(g.total_usd), 2) AS high_engagement_revenue_usd`
--      grouped by `g.region` and `ev.loyalty_tier`.

SELECT
  g.region,
  COUNT(*) AS order_count
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` AS g
WHERE g.order_date >= DATE '2026-10-01'
GROUP BY g.region
LIMIT 10;
