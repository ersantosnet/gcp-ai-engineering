---
type: Policy
title: Revenue Recognition Policy
description: Draft revenue cutoff and deferred-shipment recognition rules pending final human review.
tags:
  - finance
  - policy
  - revenue
  - draft
status: draft
stale_after: "2027-06-30"
generated:
  by: okf-enricher/0.3
  at: "2026-11-20T09:00:00Z"
sources:
  - id: rev-draft
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: Preliminary Revenue Cutoff Proposal
    author: okf-enricher/0.3
    last_modified: "2026-11-20"
---

# Revenue Recognition Policy (Draft)

This unverified `draft` policy outlines proposed cutoff timing rules for [Net Revenue](../metrics/revenue.md) sourced from [Orders](../tables/orders.md)[^rev-draft].

## Proposed Rules (Pending Controller Approval)

- Recognize merchandise revenue on shipment confirmation rather than checkout timestamp for backordered SKUs.
- Keep sales tax (`tax_amount`) excluded from net revenue across all jurisdictions.
- Because this concept has `status: draft` and no current `verified` entry (`unverified` trust tier), consumers must rank stable, human-reviewed policies ahead of it during conflict resolution.

[^rev-draft]: Draft generated during November 2026 policy review (`2026-11-20`).
