-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.4 Capstone [LIVE-CORE]: Governed Borderless Lakehouse Read-Only Gold Queries.
-- All writable assets are co-located in `${BQ_REGION}` (default `us-central1`).

-- 1. Four-Part P.C.N.T Gold Apache Iceberg Catalog Revenue Summary
SELECT
  region,
  channel,
  COUNT(*) AS order_count,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd,
  ROUND(AVG(total_usd), 2) AS avg_order_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
GROUP BY region, channel
ORDER BY gross_revenue_usd DESC
LIMIT 25;

-- 2. Regional Gold Serving View Summary (Co-Located us-central1)
SELECT
  region,
  tier,
  order_count,
  ROUND(CAST(gross_revenue_usd AS FLOAT64), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.lakehouse_gold.regional_revenue_v`
ORDER BY gross_revenue_usd DESC
LIMIT 25;

-- 3. Primary Workshop Gold Orders Table (RLS-Protected)
SELECT
  region,
  COUNT(*) AS rls_visible_orders,
  COALESCE(ROUND(SUM(CAST(total_usd AS FLOAT64)), 2), 0.0) AS rls_visible_revenue_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
GROUP BY region
ORDER BY region ASC
LIMIT 20;
