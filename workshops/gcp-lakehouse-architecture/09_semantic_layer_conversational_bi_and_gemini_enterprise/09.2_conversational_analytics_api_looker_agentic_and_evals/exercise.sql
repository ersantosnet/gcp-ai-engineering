-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.2 Exercise [LIVE-CORE, Break-It #15a]: Remediate ungrounded net revenue SQL
-- against the certified Knowledge Studio Context Set contract.
--
-- TODO:
--   1. Fix the join predicate so orders join customers on `customer_id` (not `region`).
--   2. Restrict rows to `o.status = 'COMPLETED'`.
--   3. Compute `net_revenue_usd` as `SUM(o.total_usd - COALESCE(o.refund_usd, NUMERIC '0'))`.
--   4. Return `c.tier`, `completed_order_count`, and `net_revenue_usd`.

WITH orders_sample AS (
  SELECT 'ORD-1' AS order_id, 'CUST-1' AS customer_id, 'us-central1' AS region, 'COMPLETED' AS status, NUMERIC '200.00' AS total_usd, NUMERIC '25.00' AS refund_usd
  UNION ALL
  SELECT 'ORD-2', 'CUST-2', 'us-central1', 'COMPLETED', NUMERIC '100.00', NUMERIC '0.00'
  UNION ALL
  SELECT 'ORD-3', 'CUST-1', 'us-central1', 'CANCELLED', NUMERIC '500.00', NUMERIC '0.00'
  UNION ALL
  SELECT 'ORD-4', 'CUST-3', 'us-east1', 'COMPLETED', NUMERIC '300.00', NUMERIC '50.00'
),
customers_sample AS (
  SELECT 'CUST-1' AS customer_id, 'us-central1' AS region, 'ENTERPRISE' AS tier
  UNION ALL
  SELECT 'CUST-2', 'us-central1', 'PLUS'
  UNION ALL
  SELECT 'CUST-3', 'us-east1', 'ENTERPRISE'
)
SELECT
  c.tier,
  COUNT(*) AS completed_order_count,
  SUM(o.total_usd) AS net_revenue_usd
FROM orders_sample AS o
INNER JOIN customers_sample AS c
  ON o.region = c.region
GROUP BY c.tier
ORDER BY c.tier ASC
LIMIT 25;
