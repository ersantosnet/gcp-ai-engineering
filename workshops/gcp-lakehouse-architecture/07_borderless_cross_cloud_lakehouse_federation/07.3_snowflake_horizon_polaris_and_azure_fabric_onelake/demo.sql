-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.3 [LIVE-EXTERNAL] — Snowflake Horizon / Apache Polaris Iceberg REST Federation
-- and Azure ADLS Gen2 / Microsoft Fabric OneLake Interoperability.
-- Regional GCP compute & cache location: ${BQ_REGION} (default: us-central1).
-- External prerequisites:
--   * Snowflake Horizon or Apache Polaris Iceberg REST endpoint with read-only OAuth2/OIDC
--     credentials stored in a regional Secret Manager secret in ${BQ_REGION}.
--   * Azure Blob / ADLS Gen2 container or OneLake path authorized via Microsoft Entra ID WIF.

-- 1. Four-part P.C.N.T read across a Snowflake Horizon / Apache Polaris federated catalog
SELECT
  inv.warehouse_region,
  inv.sku_category,
  COUNT(DISTINCT inv.sku_id) AS active_skus,
  SUM(inv.on_hand_units) AS total_on_hand_units,
  ROUND(SUM(inv.inventory_value_usd), 2) AS total_inventory_usd
FROM `${PROJECT_ID}.snowflake_horizon_catalog.supply_chain.inventory_iceberg` AS inv
WHERE inv.snapshot_date = DATE '2026-10-31'
GROUP BY inv.warehouse_region, inv.sku_category
ORDER BY total_inventory_usd DESC
LIMIT 50;

-- 2. Azure ADLS Gen2 / Blob Iceberg external table over a BigQuery Cross-Cloud Connection (GA)
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.ext_azure_onelake_retail_pos`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.azure_entra_cross_cloud_conn`
OPTIONS (
  format = 'ICEBERG',
  uris = ['azure://acmeexamplelake.blob.core.windows.net/onelake-retail/pos_sales/metadata/v1.metadata.json']
);

-- 3. Federated cross-cloud join: Snowflake Horizon inventory + Azure OneLake POS + GCP Gold targets
SELECT
  inv.sku_category,
  pos.store_region,
  SUM(pos.units_sold) AS units_sold_oct,
  SUM(inv.on_hand_units) AS on_hand_units,
  ROUND(SAFE_DIVIDE(SUM(pos.units_sold), NULLIF(SUM(inv.on_hand_units), 0)), 4) AS sell_through_ratio
FROM `${PROJECT_ID}.snowflake_horizon_catalog.supply_chain.inventory_iceberg` AS inv
INNER JOIN `${PROJECT_ID}.${BQ_DATASET}.ext_azure_onelake_retail_pos` AS pos
  ON inv.sku_id = pos.sku_id
WHERE inv.snapshot_date = DATE '2026-10-31'
  AND pos.sale_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
GROUP BY inv.sku_category, pos.store_region
ORDER BY units_sold_oct DESC
LIMIT 25;

-- 4. Regional Materialized View Replica caching hot Azure OneLake POS rollups in ${BQ_REGION}
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.mv_azure_pos_daily_summary`
OPTIONS (
  enable_refresh = true,
  refresh_interval_minutes = 120,
  max_staleness = INTERVAL '4' HOUR
)
AS
SELECT
  sale_date,
  store_region,
  SUM(units_sold) AS total_units_sold,
  SUM(gross_sales_usd) AS total_gross_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.ext_azure_onelake_retail_pos`
GROUP BY sale_date, store_region;
