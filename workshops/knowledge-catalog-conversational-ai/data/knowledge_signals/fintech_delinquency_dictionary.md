# SOP-FIN-02: Loan Ledger Column Codes

- `dpd_bkt_cd`: Days-past-due bucket (`B0`=current, `B1`=1-29, `B2`=30-59, `B3`=60-89, `B4`=90+).
- `int_accr_bp`: Accrued interest rate in basis points; divide by `10000.0` for decimal rate.
- `woff_flg`: Write-off flag (`1` = charged off, `0` = active).
- **Default vs 30+ DPD:** Regulatory default requires `dpd_bkt_cd = 'B4'` OR `woff_flg = 1`; early delinquency (30+ DPD) includes `B2`, `B3`, and `B4`.
