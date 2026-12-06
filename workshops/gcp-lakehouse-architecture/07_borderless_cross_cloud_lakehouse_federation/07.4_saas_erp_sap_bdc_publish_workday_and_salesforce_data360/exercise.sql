-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.4 [LIVE-EXTERNAL] — Exercise SQL Stub (SAP BDC + Salesforce Data 360 DMO/CIO Join).
-- TODO:
--   1. Join SAP BDC `billing_document_items` (`sap`) with Salesforce Data 360 DMO
--      `unified_account` (`dmo`) on `sap.erp_customer_id = dmo.external_erp_id` and
--      LEFT JOIN CIO `account_lifetime_value` (`cio`) on `unified_account_id`.
--   2. Filter `sap.posting_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'` and
--      `sap.currency_code = 'USD'`.
--   3. Group by `dmo.account_tier` and compute `sap_billed_usd`, `avg_ltv_usd`, and
--      `SAFE_DIVIDE(SUM(sap.net_invoice_amount), NULLIF(SUM(cio.predicted_ltv_usd), 0))`
--      as `ltv_realization_ratio`.

SELECT
  sap.company_code,
  ROUND(SUM(sap.net_invoice_amount), 2) AS sap_billed_usd
FROM `${PROJECT_ID}.sap_bdc_delta_catalog.finance_s4.billing_document_items` AS sap
WHERE sap.posting_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
GROUP BY sap.company_code
LIMIT 10;
