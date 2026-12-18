---
type: Learning
title: COGS LEFT JOIN Trap
description: Operational learning explaining why fulfillment, shipping, and payment cost tables require LEFT JOIN aggregation before subtracting from order revenue.
tags:
  - retail
  - cogs
  - sql-pitfall
provenance:
  generated_by: curate-context/0.2
  generated_at: "2026-10-18T14:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: finance-ops
stale_after: "2027-12-31"
x-kc-document-type: learning
---

# COGS LEFT JOIN Trap

When computing [Gross Margin](../documents/concepts/gross-margin.md) over [Orders](../assets/orders.md), pre-aggregate each cost table by `order_id` and attach `fulfillment_costs`, `shipping_costs`, and `payment_fees` with `LEFT JOIN` plus `COALESCE(..., 0)`. Using inner joins silently drops digital or zero-fee orders, while omitting those tables inflates gross margin.
