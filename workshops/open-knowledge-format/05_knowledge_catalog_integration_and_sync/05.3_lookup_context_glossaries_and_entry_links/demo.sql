-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.3: Knowledge Catalog Grounded GoogleSQL (schema-join & FQN Guard Patterns)
-- All queries are strictly read-only SELECT/WITH statements using named `@param` bindings
-- and zero `INFORMATION_SCHEMA` references so `okf_lab.attestation` and `tools/bq_dry_run.py`
-- validate them cleanly.

-- 1. Schema-Join Verified 4-Component COGS Gross Margin (2-Part Dataset FQN)
-- Guided by Knowledge Catalog `schema-join` EntryLinks (precedence: USER > TABLE_CONSTRAINTS)
-- and Business Glossary `definition` links for Acme Retail Gross Margin.
WITH completed_orders AS (
  SELECT
    o.order_id,
    o.channel,
    o.region,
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
  co.channel,
  COUNT(DISTINCT co.order_id) AS completed_order_count,
  ROUND(SUM(co.net_revenue), 2) AS net_revenue,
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
  ON co.order_id = pf.order_id
GROUP BY co.channel
ORDER BY net_revenue DESC;

-- 2. Allowlisted 3-Part Project FQN Check (Data Product Regional Revenue Summary)
-- Demonstrates an explicitly project-qualified BigQuery FQN (`my-project-id.okf_workshop.orders`)
-- that passes `okf_lab.attestation.check_fqn_allowed(..., allowed_projects={"my-project-id"})`
-- while blocking unauthorized cross-project references.
SELECT
  o.region,
  COUNT(*) AS order_count,
  ROUND(SUM(o.net_revenue), 2) AS regional_net_revenue
FROM `my-project-id.okf_workshop.orders` AS o
WHERE o.order_status = 'COMPLETED'
  AND o.order_date >= @since_date
GROUP BY o.region
ORDER BY regional_net_revenue DESC;
