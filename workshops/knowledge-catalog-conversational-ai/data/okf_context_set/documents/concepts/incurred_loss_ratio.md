---
title: Incurred Loss Ratio
okf_version: "0.2"
kind: concept
glossary_term: incurred-loss-ratio
provenance: actuarial-stewardship
stale_after: "2027-06-30"
verified: true
attestation: "chief-actuary-office"
---

# Incurred Loss Ratio (ILR)

`SAFE_DIVIDE(SUM(c.paid_loss_usd + c.ibnr_reserve_usd - c.subrogation_usd), SUM(p.earned_premium_usd))` joining `ins_claims_txn c` to `ins_policy_master p` on `policy_id`. Halt executive synthesis if Auto DQ completeness or freshness fails on `ins_claims_txn`.
