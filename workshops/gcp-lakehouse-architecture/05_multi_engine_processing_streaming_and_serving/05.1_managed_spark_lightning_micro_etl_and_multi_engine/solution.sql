-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.1 [LIVE-OPT-IN] — Reference Solution SQL.
-- Writable location: ${BQ_REGION} (default: us-central1).

-- 1. Four-part P.C.N.T multi-engine aggregation over the Iceberg REST catalog table
SELECT
  region,
  channel,
  COUNT(*) AS order_count,
  ROUND(AVG(total_usd), 2) AS avg_order_usd,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE order_date >= DATE '2026-01-01'
GROUP BY region, channel
HAVING COUNT(*) >= 1
ORDER BY gross_revenue_usd DESC
LIMIT 50;

-- 2. Filtered ISO GQL traversal over the zero-copy Iceberg-backed property graph
GRAPH `${PROJECT_ID}.${BQ_DATASET}.lakehouse_commerce_graph`
MATCH (c:Customer)-[p:PLACED]->(o:OrderNode)
WHERE c.region = 'us-central1'
  AND o.total_usd >= 50.0
RETURN
  c.customer_id AS customer_id,
  c.tier AS customer_tier,
  COUNT(o.order_id) AS qualifying_orders,
  ROUND(SUM(p.total_usd), 2) AS total_spend_usd
GROUP BY customer_id, customer_tier
ORDER BY total_spend_usd DESC
LIMIT 25;
