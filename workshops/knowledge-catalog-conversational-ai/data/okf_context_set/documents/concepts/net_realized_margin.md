---
title: Net Realized Margin
okf_version: "0.2"
kind: concept
glossary_term: net-realized-margin
provenance: finance-controlling
stale_after: "2027-06-30"
verified: true
attestation: "cfo-metrics-council"
---

# Net Realized Margin

Compute `ROUND(SUM(gross_margin_usd), 2)` from `kc_ai_workshop.retail_fct_orders_certified` with `WHERE status NOT IN ('Cancelled', 'Returned')`. Equivalent to `SUM((sale_price - unit_cost) * quantity)` over active and completed orders.
