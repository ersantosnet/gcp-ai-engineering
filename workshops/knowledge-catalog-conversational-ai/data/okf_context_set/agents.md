---
title: Enterprise Conversational Analytics Routing Instructions
okf_version: "0.2"
kind: agents
provenance: data-platform-stewardship
stale_after: "2027-06-30"
verified: true
attestation: "steward-review-2026-q4"
---

# Progressive-Disclosure Context Instructions

Start with this entrypoint before loading asset files or concept definitions.

1. Route Retail margin queries to `assets/retail_fct_orders_certified.md` and `documents/concepts/net_realized_margin.md`.
2. Route FinTech delinquency and interest-rate queries to `assets/fintech_loan_ledger.md` and `query-templates/fintech_delinquency_rate.md`.
3. Route Insurance loss-ratio queries to `documents/concepts/incurred_loss_ratio.md` and check Auto DQ freshness first.
4. Block `thelook_users_copy`, `kc_banking_customers_pii`, `stg_pii_leak_demo`, and `INFORMATION_SCHEMA` at `0 B` billed.
