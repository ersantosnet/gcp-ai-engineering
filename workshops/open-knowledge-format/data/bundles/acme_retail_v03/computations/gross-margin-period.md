---
type: Attested Computation
title: Period Gross Margin (4-Component COGS)
description: Sanctioned BigQuery SQL computation calculating retail gross margin over a date window with all four COGS components.
tags:
  - finance
  - margin
  - cogs
  - attested
  - bigquery
status: stable
stale_after: "2027-12-31"
runtime: bigquery
parameters:
  - name: start_date
    type: date
    required: true
  - name: end_date
    type: date
    required: true
executor:
  resource: ../skills/run-on-bq.md
  receipt:
    - job_id
    - executed_sql
    - parameters
    - result
attester:
  resource: ../attesters/sql_equality.py
generated:
  by: okf-enricher/0.3
  at: "2026-11-20T09:15:00Z"
verified:
  - by: human:finance-controller
    at: "2026-11-20T14:00:00Z"
sources:
  - id: margin-std
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Acme Retail 4-Component COGS Standard SQL
    author: human:finance-controller
    last_modified: "2026-11-19"
---

# Period Gross Margin (4-Component COGS)

Implements the certified [Gross Margin](../metrics/gross-margin.md) definition under [Margin Reporting Standard](../policies/margin-standard.md) over [Orders](../tables/orders.md)[^margin-std]. Agents must bind `@start_date` and `@end_date` via BigQuery named query parameters through [Run on BigQuery](../skills/run-on-bq.md) and verify every returned receipt with [SQL Equality Attester](../attesters/sql_equality.py).

## Computation

```sql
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
  ON co.order_id = pf.order_id
```

[^margin-std]: Reconciled with Finance Ops 4-component COGS accounting schedule (`2026-11-19`).
