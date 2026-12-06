-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.2 [LIVE-CORE, Break-It #15a]: Compare ungrounded Conversational SQL
-- (gross revenue + region fan-out join) against Context-Set-grounded net revenue SQL.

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
),
-- Break-It #15a: Ungrounded SQL omits status filter, skips refund deduction, and joins on region
ungrounded_hallucination AS (
  SELECT
    c.tier,
    SUM(o.total_usd) AS ungrounded_revenue_usd,
    COUNT(*) AS ungrounded_row_count
  FROM orders_sample AS o
  INNER JOIN customers_sample AS c
    ON o.region = c.region
  GROUP BY c.tier
),
-- Remediated: Context-Set-grounded SQL joins on customer_id, filters COMPLETED, subtracts refunds
grounded_net_revenue AS (
  SELECT
    c.tier,
    SUM(o.total_usd - COALESCE(o.refund_usd, NUMERIC '0')) AS grounded_net_revenue_usd,
    COUNT(DISTINCT o.order_id) AS completed_order_count
  FROM orders_sample AS o
  INNER JOIN customers_sample AS c
    ON o.customer_id = c.customer_id
  WHERE o.status = 'COMPLETED'
  GROUP BY c.tier
)
SELECT
  g.tier,
  g.completed_order_count,
  g.grounded_net_revenue_usd,
  u.ungrounded_row_count,
  u.ungrounded_revenue_usd,
  u.ungrounded_revenue_usd - g.grounded_net_revenue_usd AS inflation_error_usd,
  ROUND(SAFE_DIVIDE(u.ungrounded_revenue_usd, NULLIF(g.grounded_net_revenue_usd, 0)), 2) AS inflation_ratio
FROM grounded_net_revenue AS g
INNER JOIN ungrounded_hallucination AS u
  ON g.tier = u.tier
ORDER BY g.tier ASC
LIMIT 25;
