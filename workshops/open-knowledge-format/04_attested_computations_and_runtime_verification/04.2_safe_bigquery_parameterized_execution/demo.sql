-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.2: Parameterized BigQuery Attested Computation Templates (`acme_retail_v03`)
-- Statement 1 matches `data/bundles/acme_retail_v03/computations/gross-margin-period.md` token-for-token.
-- Statement 2 matches `data/bundles/acme_retail_v03/computations/revenue-ytd.md` token-for-token.

-- 1. Period Gross Margin (4-Component COGS)
-- Named parameters: @start_date (DATE), @end_date (DATE)
-- Inner JOIN on `product_cogs` (`order_lines` + `products`); LEFT JOINs on
-- `fulfillment_cogs`, `shipping_cogs`, and `payment_cogs`.
WITH completed_orders AS (
  SELECT
    o.order_id,
    o.net_revenue
  FROM okf_workshop.orders AS o
  WHERE o.order_status = 'COMPLETED'
    AND o.order_date BETWEEN @start_date AND @end_date
),
product_cogs AS (
  SELECT
    ol.order_id,
    SUM(ol.quantity * p.cost) AS product_cost
  FROM okf_workshop.order_lines AS ol
  JOIN okf_workshop.products AS p
    ON ol.product_id = p.product_id
  GROUP BY ol.order_id
),
fulfillment_cogs AS (
  SELECT
    fc.order_id,
    SUM(fc.allocated_cost) AS fulfillment_cost
  FROM okf_workshop.fulfillment_costs AS fc
  GROUP BY fc.order_id
),
shipping_cogs AS (
  SELECT
    sc.order_id,
    SUM(sc.shipping_cost) AS shipping_cost
  FROM okf_workshop.shipping_costs AS sc
  GROUP BY sc.order_id
),
payment_cogs AS (
  SELECT
    pf.order_id,
    SUM(pf.fee_amount) AS payment_fee
  FROM okf_workshop.payment_fees AS pf
  GROUP BY pf.order_id
)
SELECT
  ROUND(SUM(co.net_revenue), 2) AS revenue,
  ROUND(SUM(pc.product_cost), 2) AS product_cost,
  ROUND(COALESCE(SUM(fc.fulfillment_cost), 0), 2) AS fulfillment_cost,
  ROUND(COALESCE(SUM(sc.shipping_cost), 0), 2) AS shipping_cost,
  ROUND(COALESCE(SUM(pf.payment_fee), 0), 2) AS payment_fee,
  ROUND(
    SUM(co.net_revenue)
    - SUM(pc.product_cost)
    - COALESCE(SUM(fc.fulfillment_cost), 0)
    - COALESCE(SUM(sc.shipping_cost), 0)
    - COALESCE(SUM(pf.payment_fee), 0),
    2
  ) AS gross_margin,
  ROUND(
    SAFE_DIVIDE(
      SUM(co.net_revenue)
      - SUM(pc.product_cost)
      - COALESCE(SUM(fc.fulfillment_cost), 0)
      - COALESCE(SUM(sc.shipping_cost), 0)
      - COALESCE(SUM(pf.payment_fee), 0),
      SUM(co.net_revenue)
    ),
    4
  ) AS gross_margin_pct
FROM completed_orders AS co
JOIN product_cogs AS pc
  ON co.order_id = pc.order_id
LEFT JOIN fulfillment_cogs AS fc
  ON co.order_id = fc.order_id
LEFT JOIN shipping_cogs AS sc
  ON co.order_id = sc.order_id
LEFT JOIN payment_cogs AS pf
  ON co.order_id = pf.order_id;

-- 2. Year-to-Date Net Revenue
-- Named parameter: @fiscal_year (INT64)
SELECT
  EXTRACT(YEAR FROM o.order_date) AS fiscal_year,
  COUNT(DISTINCT o.order_id) AS completed_orders,
  ROUND(SUM(o.net_revenue), 2) AS net_revenue
FROM okf_workshop.orders AS o
WHERE o.order_status = 'COMPLETED'
  AND EXTRACT(YEAR FROM o.order_date) = @fiscal_year
GROUP BY fiscal_year;
