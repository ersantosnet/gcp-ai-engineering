---
type: BigQuery Table
title: Orders
description: Context Set asset document for okf_workshop.orders.
resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
tags:
  - retail
  - orders
  - asset
provenance:
  generated_by: curate-context/0.2
  generated_at: "2026-10-01T10:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: data-platform
stale_after: "2027-12-31"
x-kc-entry-type: bigquery-table
---

# Orders (`okf_workshop.orders`)

Context Set asset entry representing `okf_workshop.orders` (grain: one row per `order_id`). Filter on `order_status = 'COMPLETED'` before joining cost tables.

See [Gross Margin](../documents/concepts/gross-margin.md) and [COGS LEFT JOIN Trap](../learnings/cogs_left_join_trap.md).
