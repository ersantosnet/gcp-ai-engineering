-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.4 Capstone Exercise [LIVE-CORE]: Build a governed 4-part P.C.N.T Gold rollup.
-- TODO:
--   1. Query `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
--      (never mixing US public datasets directly with us-central1 writable tables).
--   2. Group by `region` and `channel`, computing `order_count`, `gross_revenue_usd`,
--      and percentage share of total revenue via a window function.
--   3. Keep the query strictly read-only (`SELECT` / `WITH`) for sql_guard compatibility.

SELECT
  region,
  channel,
  COUNT(*) AS order_count
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
GROUP BY region, channel
ORDER BY order_count DESC
LIMIT 20;
