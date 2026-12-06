---
title: Parameterized FinTech Delinquency & Default Query Template
okf_version: "0.2"
kind: query-template
provenance: credit-risk-analytics
stale_after: "2027-06-30"
verified: true
attestation: "credit-risk-lead"
---

# Regulatory Default vs 30+ DPD Template

```sql
SELECT
  prod_seg_cd,
  COUNT(*) AS loan_count,
  SAFE_DIVIDE(COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1), COUNT(*)) AS regulatory_default_rate,
  SAFE_DIVIDE(
    SUM(IF(dpd_bkt_cd IN ('B2', 'B3', 'B4'), prin_bal_usd, 0)),
    SUM(prin_bal_usd)
  ) AS dpd_30plus_balance_share
FROM `kc_ai_workshop.fintech_loan_ledger`
WHERE prod_seg_cd = @product_segment
GROUP BY prod_seg_cd;
```
