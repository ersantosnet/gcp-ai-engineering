-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.2 [LIVE-EXTERNAL] — Reference Solution SQL (Federated Unity Catalog + GCP Join).

SELECT
  g.region,
  ev.loyalty_tier,
  COUNT(DISTINCT g.order_id) AS order_count,
  ROUND(SUM(g.total_usd), 2) AS high_engagement_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` AS g
INNER JOIN `${PROJECT_ID}.unity_federated_catalog.gold.customer_engagement_uniform` AS ev
  ON g.customer_id = ev.customer_id
WHERE g.order_date >= DATE '2026-10-01'
  AND ev.engagement_score >= 0.5
GROUP BY g.region, ev.loyalty_tier
ORDER BY high_engagement_revenue_usd DESC
LIMIT 25;
