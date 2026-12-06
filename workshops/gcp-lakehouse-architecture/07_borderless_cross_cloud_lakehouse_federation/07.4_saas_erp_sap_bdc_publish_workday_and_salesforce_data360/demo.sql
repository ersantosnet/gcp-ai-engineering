-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.4 [LIVE-EXTERNAL] — Enterprise SaaS & ERP Federation:
-- SAP BDC (Federated Delta Lake Catalog + Zero-Copy Publish), Workday Data Lake,
-- and Salesforce Data 360 (DLO / DMO / CIO via BigQuery Cross-Cloud Connections).
-- Regional GCP compute & publish location: ${BQ_REGION} (default: us-central1).
-- External prerequisites: SAP BDC Delta Sharing connection + directional VPC-SC rules,
-- Workday Data Lake connection, and Salesforce Data 360 zero-copy connection.

-- 1. Inbound query of live SAP BDC Finance & Supply Chain data products (Delta Sharing)
SELECT
  sap.company_code,
  sap.fiscal_period,
  sap.currency_code,
  COUNT(*) AS invoice_lines,
  ROUND(SUM(sap.net_invoice_amount), 2) AS total_invoiced_amount
FROM `${PROJECT_ID}.sap_bdc_delta_catalog.finance_s4.billing_document_items` AS sap
WHERE sap.posting_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
GROUP BY sap.company_code, sap.fiscal_period, sap.currency_code
ORDER BY total_invoiced_amount DESC
LIMIT 50;

-- 2. Join SAP BDC invoices with Salesforce Data 360 canonical DMO (Account) and Gold CIO (LTV)
SELECT
  dmo.account_tier,
  sap.company_code,
  COUNT(DISTINCT dmo.unified_account_id) AS unified_accounts,
  ROUND(SUM(sap.net_invoice_amount), 2) AS sap_billed_usd,
  ROUND(AVG(cio.predicted_ltv_usd), 2) AS avg_sfdc_predicted_ltv_usd
FROM `${PROJECT_ID}.sap_bdc_delta_catalog.finance_s4.billing_document_items` AS sap
INNER JOIN `${PROJECT_ID}.salesforce_data360_catalog.crm_dmo.unified_account` AS dmo
  ON sap.erp_customer_id = dmo.external_erp_id
LEFT JOIN `${PROJECT_ID}.salesforce_data360_catalog.crm_cio.account_lifetime_value` AS cio
  ON dmo.unified_account_id = cio.unified_account_id
WHERE sap.posting_date >= DATE '2026-10-01'
  AND sap.currency_code = 'USD'
GROUP BY dmo.account_tier, sap.company_code
ORDER BY sap_billed_usd DESC
LIMIT 25;

-- 3. Workday Data Lake workforce capacity joined with SAP cost centers (zero-copy HR + Finance)
SELECT
  wd.cost_center_id,
  wd.department_name,
  COUNT(DISTINCT wd.worker_id) AS active_headcount,
  ROUND(SUM(wd.fte_allocation), 2) AS total_fte
FROM `${PROJECT_ID}.workday_federated_catalog.hr_core.active_workers` AS wd
WHERE wd.effective_date = DATE '2026-10-31'
  AND wd.worker_status = 'ACTIVE'
GROUP BY wd.cost_center_id, wd.department_name
ORDER BY total_fte DESC
LIMIT 30;

-- 4. Gold Demand Forecast table prepared for SAP BDC zero-copy publish in ${BQ_REGION}
--    Enforces NOT NULL primary key columns (mapped to Iceberg identifier-field-ids)
--    so Break-It #12c never blocks `gcloud biglake data-product-sharing publish`.
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.gold_demand_forecast_sap_publish` (
  forecast_id STRING NOT NULL,
  week_start_date DATE NOT NULL,
  material_number STRING NOT NULL,
  plant_code STRING NOT NULL,
  predicted_units INT64 NOT NULL,
  confidence_score FLOAT64,
  PRIMARY KEY (forecast_id, week_start_date) NOT ENFORCED
)
PARTITION BY week_start_date
CLUSTER BY plant_code, material_number
OPTIONS (
  description = 'SAP BDC publish-ready Gold demand forecast with non-nullable composite key.'
);
