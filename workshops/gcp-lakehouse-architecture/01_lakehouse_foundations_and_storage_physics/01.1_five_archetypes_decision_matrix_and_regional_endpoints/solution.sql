-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.1 Solution SQL: Query a 4-part P.C.N.T Lakehouse Iceberg REST Gold table
-- co-located in `${BQ_REGION}` (`us-central1`).

SELECT
  region,
  COUNT(*) AS order_count,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE order_date >= DATE '2026-01-01'
GROUP BY region
ORDER BY gross_revenue_usd DESC
LIMIT 20;
