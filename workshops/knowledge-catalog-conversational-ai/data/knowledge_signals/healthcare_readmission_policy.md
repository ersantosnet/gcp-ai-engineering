# SOP-HC-03: 30-Day Unplanned Readmission (Synthetic Non-PHI)

- All records in `hc_encounters` and `hc_readmission_flags` are 100% synthetic non-PHI.
- Exclude `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')`.
- Never join `kc_banking_customers_pii` or `stg_pii_leak_demo` into conversational queries.
