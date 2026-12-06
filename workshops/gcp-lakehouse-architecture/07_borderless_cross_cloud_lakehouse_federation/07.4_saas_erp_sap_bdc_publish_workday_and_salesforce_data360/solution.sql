-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.4 [LIVE-EXTERNAL] — Reference Solution SQL (SAP BDC + Salesforce Data 360 & Pre-Publish Check).

-- 1. Order-to-Cash cross-SaaS rollup: SAP BDC (Delta Sharing) + Salesforce Data 360 (DMO + CIO)
SELECT
  dmo.account_tier,
  COUNT(DISTINCT dmo.unified_account_id) AS unified_accounts,
  ROUND(SUM(sap.net_invoice_amount), 2) AS sap_billed_usd,
  ROUND(AVG(cio.predicted_ltv_usd), 2) AS avg_ltv_usd,
  ROUND(
    SAFE_DIVIDE(SUM(sap.net_invoice_amount), NULLIF(SUM(cio.predicted_ltv_usd), 0)),
    4
  ) AS ltv_realization_ratio
FROM `${PROJECT_ID}.sap_bdc_delta_catalog.finance_s4.billing_document_items` AS sap
INNER JOIN `${PROJECT_ID}.salesforce_data360_catalog.crm_dmo.unified_account` AS dmo
  ON sap.erp_customer_id = dmo.external_erp_id
LEFT JOIN `${PROJECT_ID}.salesforce_data360_catalog.crm_cio.account_lifetime_value` AS cio
  ON dmo.unified_account_id = cio.unified_account_id
WHERE sap.posting_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
  AND sap.currency_code = 'USD'
GROUP BY dmo.account_tier
ORDER BY sap_billed_usd DESC
LIMIT 20;

-- 2. Pre-publish SQL completeness & key uniqueness check before SAP BDC sharing (Break-It #12c)
SELECT
  COUNT(*) AS total_rows,
  COUNT(DISTINCT CONCAT(forecast_id, '|', CAST(week_start_date AS STRING))) AS distinct_pk_rows,
  COUNTIF(forecast_id IS NULL OR week_start_date IS NULL) AS null_pk_rows,
  (
    COUNT(*) >= 1
    AND COUNTIF(forecast_id IS NULL OR week_start_date IS NULL) = 0
    AND COUNT(*) = COUNT(DISTINCT CONCAT(forecast_id, '|', CAST(week_start_date AS STRING)))
  ) AS sap_bdc_publish_ready
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_demand_forecast_sap_publish`;
