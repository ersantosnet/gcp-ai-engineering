---
type: Metric
title: Gross Margin
description: Certified retail gross margin subtracting all four COGS components (product, fulfillment, shipping, and payment fees) from net revenue.
tags:
  - retail
  - finance
  - margin
  - cogs
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-15T12:00:00Z"
verified:
  - by: human:finance-controller
    at: "2026-10-16T11:00:00Z"
usage_window:
  from: "2026-07-01"
  to: "2026-10-01"
sources:
  - id: cogs-audit
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Q3 2026 Finance COGS Reconciliation Workpaper
    author: human:finance-controller
    usage_count: 3420
    last_modified: "2026-10-12"
---

# Gross Margin (4-Component COGS)

Gross Margin measures retained merchandise profit after deducting all **four** Cost of Goods Sold (COGS) components from [Net Revenue](revenue.md)[^cogs-audit]. Dropping any of the three `LEFT JOIN` operational cost tables silently inflates reported margin by 10 to 15 percentage points.

## Four Required COGS Components

| Component | Source Table(s) | Join Semantics | Expression |
| :--- | :--- | :--- | :--- |
| `product_cost` | `order_lines` + `products` | Inner `JOIN` | `SUM(ol.quantity * p.cost)` |
| `fulfillment_cost` | `fulfillment_costs` | `LEFT JOIN` | `SUM(fc.allocated_cost)` |
| `shipping_cost` | `shipping_costs` | `LEFT JOIN` | `SUM(sc.shipping_cost)` |
| `payment_fee` | `payment_fees` | `LEFT JOIN` | `SUM(pf.fee_amount)` |

## Calculation

- `gross_margin = revenue - (product_cost + fulfillment_cost + shipping_cost + payment_fee)`
- `gross_margin_pct = SAFE_DIVIDE(gross_margin, revenue)`

## Authoritative Computation & Governance

- Execute [Period Gross Margin](../computations/gross-margin-period.md) to obtain an attested figure for any date range.
- Governed by [Margin Reporting Standard](../policies/margin-standard.md).
- Supersedes [Gross Margin (Legacy 1-Component COGS)](gross-margin-legacy.md).
- Reads primary order records from [Orders](../tables/orders.md).

[^cogs-audit]: Reconciled against Q3 2026 general ledger COGS accounts by Finance Ops (`2026-10-12`).
