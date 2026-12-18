---
type: Metric
title: Gross Margin
description: Retail gross margin subtracting product, fulfillment, shipping, and payment COGS components from net revenue.
tags:
  - retail
  - finance
  - margin
provenance:
  generated_by: okf-enricher/0.2
  generated_at: "2026-08-15T12:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: finance-ops
stale_after: "2027-06-30"
x-legacy-owner: retail-bi
related_paths:
  - tables/orders.md
---

# Gross Margin

Gross Margin deducts `product_cost`, `fulfillment_cost`, `shipping_cost`, and `payment_fee` from completed `net_revenue`.

In OKF v0.2, bundle-root references such as `tables/orders.md` were declared relative to the bundle root (captured here in frontmatter `related_paths`). Migrating to OKF v0.3 rewrites those references to file-relative paths (`../tables/orders.md`), converts `provenance` to `generated` plus `sources`, and converts boolean `verified: true` plus `attestation` to a structured `verified` list while preserving `x-legacy-owner`.
