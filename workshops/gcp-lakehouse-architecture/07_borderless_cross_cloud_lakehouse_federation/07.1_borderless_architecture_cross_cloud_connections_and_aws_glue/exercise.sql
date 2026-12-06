-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.1 [LIVE-EXTERNAL] — Exercise SQL Stub (Pruned AWS Glue Federated Rollup).
-- TODO:
--   1. Replace the starter filter with a 30-day partition predicate on `order_date`
--      (`DATE '2026-10-01'` through `DATE '2026-10-31'`) and `order_status = 'COMPLETED'`.
--   2. Project only `order_region`, `fulfillment_channel`, `COUNT(*) AS order_count`,
--      and `ROUND(SUM(net_amount_usd), 2) AS net_revenue_usd` to minimize cross-cloud egress.
--   3. Compare with `solution.sql` once complete.

SELECT
  order_region,
  COUNT(*) AS order_count
FROM `${PROJECT_ID}.glue_federated_catalog.commerce_db.orders_iceberg`
WHERE order_date >= DATE '2026-10-01'
GROUP BY order_region
LIMIT 10;
