---
type: Metric
title: Gross Margin (Legacy 1-Component COGS)
description: Deprecated pre-2025 gross margin formula subtracting only product cost and omitting fulfillment, shipping, and payment fees.
tags:
  - retail
  - finance
  - margin
  - legacy
status: deprecated
superseded_by: gross-margin.md
stale_after: "2025-01-01"
generated:
  by: okf-enricher/0.3
  at: "2026-09-01T10:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2024-06-15T14:00:00Z"
sources:
  - id: legacy-wiki
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Archived 2024 BI Gross Margin Wiki
    author: team:retail-bi
    last_modified: "2024-06-01"
---

# Gross Margin (Legacy 1-Component COGS)

> [!WARNING]
> This metric definition is **deprecated** and **stale** (`stale_after: 2025-01-01`). Consumers must follow `superseded_by` to [Gross Margin](gross-margin.md) and never cite this formula in current financial reports.

## Why This Concept Was Deprecated

Prior to 2025, legacy dashboards subtracted only wholesale `product_cost` from [Orders](../tables/orders.md) `net_revenue`[^legacy-wiki]. Omitting `fulfillment_cost`, `shipping_cost`, and `payment_fee` systematically overstated gross margin and diverged from audited general-ledger accounts.

## Replacement

Use [Gross Margin](gross-margin.md) and its attested query [Period Gross Margin](../computations/gross-margin-period.md).

[^legacy-wiki]: Historical BI documentation retired during the Q3 2026 Finance reconciliation (`2024-06-01`).
