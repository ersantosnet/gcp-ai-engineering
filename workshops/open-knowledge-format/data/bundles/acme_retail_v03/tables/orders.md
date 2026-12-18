---
type: BigQuery Table
title: Orders
description: Core customer order headers, net revenue, and fulfillment status in BigQuery.
resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
tags:
  - retail
  - orders
  - bigquery
  - core-schema
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-15T12:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2026-10-16T09:30:00Z"
usage_window:
  from: "2026-07-01"
  to: "2026-10-01"
sources:
  - id: "1"
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: BigQuery orders table DDL and 90-day query audit logs
    author: team:data-platform
    usage_count: 14820
    last_modified: "2026-10-10T18:00:00Z"
x-acme-domain: commerce-core
---

# Orders (`okf_workshop.orders`)

The `orders` table records one row per customer checkout transaction across web, mobile, and store channels[^1]. Only rows with `order_status = 'COMPLETED'` are eligible for recognized revenue and gross margin reporting.

## Schema

| Column | BigQuery Type | Nullable | Semantics |
| :--- | :--- | :---: | :--- |
| `order_id` | `STRING` | No | Primary key joining to `order_lines`, `fulfillment_costs`, `shipping_costs`, and `payment_fees`. |
| `customer_id` | `STRING` | No | Synthetic pseudonymous customer identifier. |
| `order_date` | `DATE` | No | Partition column in UTC (`YYYY-MM-DD`). |
| `order_status` | `STRING` | No | Lifecycle state (`COMPLETED`, `CANCELLED`, `REFUNDED`, `PENDING`). |
| `channel` | `STRING` | No | Sales channel (`web`, `mobile`, `store`). |
| `region` | `STRING` | No | Fulfillment and reporting region (`US-EAST`, `US-WEST`, `EU-CENTRAL`). |
| `gross_amount` | `NUMERIC` | No | Pre-discount merchandise total in USD. |
| `discount_amount` | `NUMERIC` | No | Promotional discount deducted before tax. |
| `tax_amount` | `NUMERIC` | No | Collected sales tax (excluded from net revenue). |
| `net_revenue` | `NUMERIC` | No | Recognized net merchandise revenue (`gross_amount - discount_amount`). |
| `currency_code` | `STRING` | No | ISO 4217 settlement currency (`USD`). |

## Downstream Dependencies

- [Net Revenue](../metrics/revenue.md) aggregates `net_revenue` for completed orders.
- [Gross Margin](../metrics/gross-margin.md) joins `orders` with `order_lines`, `products`, `fulfillment_costs`, `shipping_costs`, and `payment_fees`.
- [Year-to-Date Net Revenue](../computations/revenue-ytd.md) and [Period Gross Margin](../computations/gross-margin-period.md) execute sanctioned queries against this table.

[^1]: Sourced from BigQuery `okf_workshop.orders` DDL and 90-day usage telemetry (`14,820` queries between `2026-07-01` and `2026-10-01`).
