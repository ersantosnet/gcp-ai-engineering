---
type: Attested Computation
title: Year-to-Date Net Revenue
description: Sanctioned BigQuery SQL computation for completed net revenue in a specified fiscal year.
tags:
  - finance
  - revenue
  - attested
  - bigquery
status: stable
stale_after: "2027-12-31"
runtime: bigquery
parameters:
  - name: fiscal_year
    type: integer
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
  at: "2026-09-01T10:00:00Z"
verified:
  - by: human:finance-controller
    at: "2026-09-02T15:30:00Z"
sources:
  - id: orders-tbl
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Certified orders ledger table
    author: human:finance-controller
    last_modified: "2026-09-01"
---

# Year-to-Date Net Revenue

Computes certified year-to-date [Net Revenue](../metrics/revenue.md) directly from [Orders](../tables/orders.md)[^orders-tbl]. Execute using [Run on BigQuery](../skills/run-on-bq.md) and verify receipts with [SQL Equality Attester](../attesters/sql_equality.py).

## Computation

```sql
SELECT
  EXTRACT(YEAR FROM o.order_date) AS fiscal_year,
  COUNT(DISTINCT o.order_id) AS completed_orders,
  ROUND(SUM(o.net_revenue), 2) AS net_revenue
FROM okf_workshop.orders AS o
WHERE o.order_status = 'COMPLETED'
  AND EXTRACT(YEAR FROM o.order_date) = @fiscal_year
GROUP BY fiscal_year
```

[^orders-tbl]: Governed against `okf_workshop.orders` with `order_status = 'COMPLETED'`.
