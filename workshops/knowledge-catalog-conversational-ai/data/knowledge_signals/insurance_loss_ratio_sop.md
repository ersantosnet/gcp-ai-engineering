# SOP-INS-01: Incurred Loss Ratio Calculation

- **Owner:** Actuarial Analytics Stewardship
- **Formula:** `(paid_loss_usd + ibnr_reserve_usd - subrogation_usd) / earned_premium_usd`
- **Freshness Gate:** Do not publish executive loss ratios when `ins_claims_txn` fails completeness or partition freshness checks.
