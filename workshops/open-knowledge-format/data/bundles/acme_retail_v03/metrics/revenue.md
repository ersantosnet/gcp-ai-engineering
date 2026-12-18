---
type: Metric
title: Net Revenue
description: Recognized net merchandise revenue from completed customer orders, excluding sales tax and cancelled transactions.
tags:
  - retail
  - finance
  - revenue
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-09-01T10:00:00Z"
verified:
  - by: human:finance-controller
    at: "2026-09-02T15:00:00Z"
sources:
  - id: rev-policy
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Acme Retail Revenue Ledger Mapping
    author: human:finance-controller
    last_modified: "2026-08-30"
---

# Net Revenue

Net Revenue is the sum of `net_revenue` across all `COMPLETED` rows in [Orders](../tables/orders.md)[^rev-policy].

## Formula & Filters

- **Numerator:** `SUM(net_revenue)` where `net_revenue = gross_amount - discount_amount`.
- **Exclusions:** Exclude `CANCELLED`, `REFUNDED`, and `PENDING` rows, and never include `tax_amount`.
- **Authoritative Execution:** Use the attested computation [Year-to-Date Net Revenue](../computations/revenue-ytd.md) rather than ad-hoc SQL.

## Related Concepts

- [Orders](../tables/orders.md)
- [Year-to-Date Net Revenue](../computations/revenue-ytd.md)
- [Revenue Recognition Policy](../policies/revenue-recognition.md)

[^rev-policy]: Verified against the Finance Controller revenue ledger specification (`2026-08-30`).
