---
title: Certified Retail Orders Fact Table
okf_version: "0.2"
kind: asset
resource: "bigquery.googleapis.com/datasets/kc_ai_workshop/tables/retail_fct_orders_certified"
tier: GOLD
is_certified: true
provenance: retail-analytics-engineering
stale_after: "2027-06-30"
verified: true
attestation: "retail-domain-owner"
---

# `kc_ai_workshop.retail_fct_orders_certified`

Authoritative grain: one row per `order_id`. Pre-joined with `thelook_products_copy` on `product_id`.

- **Always exclude:** `status IN ('Cancelled', 'Returned')` for realized revenue and margin KPIs.
- **Never substitute:** `tmp_retail_revenue_dump_v2` (`BRONZE_ADHOC`, contains duplicate rows).
- **Primary join key:** `product_id -> thelook_products_copy.product_id`.
