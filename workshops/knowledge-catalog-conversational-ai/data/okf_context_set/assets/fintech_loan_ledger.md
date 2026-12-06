---
title: FinTech Loan Ledger
okf_version: "0.2"
kind: asset
resource: "bigquery.googleapis.com/datasets/kc_ai_workshop/tables/fintech_loan_ledger"
tier: GOLD
is_certified: true
provenance: credit-risk-stewardship
stale_after: "2027-06-30"
verified: true
attestation: "credit-risk-lead"
---

# `kc_ai_workshop.fintech_loan_ledger`

Authoritative grain: one row per `loan_id`.

- `dpd_bkt_cd`: `B0` (current), `B1` (1–29 DPD), `B2` (30–59), `B3` (60–89), `B4` (90+ DPD).
- `int_accr_bp`: basis points; divide by `10000.0` to compute decimal annual interest rate.
- `woff_flg`: `1` = charged off, `0` = active.
- Join `acct_id` to `fintech_acct_balances.acct_id` (never `kc_banking_customers_pii` or `stg_pii_leak_demo`).
