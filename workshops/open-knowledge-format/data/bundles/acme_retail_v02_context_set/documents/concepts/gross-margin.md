---
type: Metric
title: Gross Margin
description: Context Set concept defining Acme Retail four-component COGS gross margin.
tags:
  - retail
  - finance
  - margin
  - cogs
provenance:
  generated_by: curate-context/0.2
  generated_at: "2026-10-15T12:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: finance-ops
stale_after: "2027-12-31"
x-kc-document-type: concept
---

# Gross Margin

Certified Acme Retail gross margin subtracts all four COGS components (`product_cost`, `fulfillment_cost`, `shipping_cost`, and `payment_fee`) from completed net revenue in [Orders](../../assets/orders.md).

Review [COGS LEFT JOIN Trap](../../learnings/cogs_left_join_trap.md) to avoid dropping optional fulfillment, shipping, or payment fee rows.
