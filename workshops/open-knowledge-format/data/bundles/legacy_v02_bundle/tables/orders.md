---
type: BigQuery Table
title: Orders
description: Core customer order headers in Acme Retail OKF v0.2 format.
resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
tags:
  - retail
  - orders
provenance:
  generated_by: okf-enricher/0.2
  generated_at: "2026-08-01T10:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: data-platform
stale_after: "2027-06-30"
---

# Orders

Primary order header table (`okf_workshop.orders`) holding `order_id`, `customer_id`, `order_date`, `order_status`, and `net_revenue`. Only `order_status = 'COMPLETED'` rows contribute to recognized revenue and gross margin.
