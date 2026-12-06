-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.2 [LIVE-EXTERNAL] — Bidirectional Databricks Unity Catalog Federation.
-- Regional GCP compute & cache location: ${BQ_REGION} (default: us-central1).
-- External prerequisite: Databricks Unity Catalog (AWS or GCP) with EXTERNAL USE SCHEMA,
-- Delta UniForm (Iceberg reads enabled) via uniformIcebergRestCatalog, and a federated
-- Lakehouse catalog (`unity_federated_catalog`) backed by a regional secret in ${BQ_REGION}.
--
-- Reference Databricks-side SQL (executed in Databricks SQL on a GCP workspace ONLY;
-- fails on AWS/Azure workspaces per Break-It #12b):
--   ALTER TABLE main.silver.customer_events SET TBLPROPERTIES (
--     'delta.columnMapping.mode' = 'name',
--     'delta.enableIcebergCompatV2' = 'true',
--     'delta.universalFormat.enabledFormats' = 'iceberg'
--   );
--   GRANT EXTERNAL USE SCHEMA ON SCHEMA main.silver TO `gcp-lakehouse-federation-sp`;
--   CREATE CONNECTION gcp_lakehouse_conn TYPE GOOGLE_CLOUD_LAKEHOUSE OPTIONS (...);
--   CREATE FOREIGN CATALOG gcp_bl_cat USING CONNECTION gcp_lakehouse_conn
--     OPTIONS (warehouse 'bl://projects/${PROJECT_ID}/catalogs/${LAKEHOUSE_CATALOG}');

-- 1. Inbound GoogleSQL read of a Delta UniForm table registered in Databricks Unity Catalog
SELECT
  ev.event_date,
  ev.event_type,
  ev.workspace_source,
  COUNT(*) AS event_count,
  COUNT(DISTINCT ev.customer_id) AS unique_customers
FROM `${PROJECT_ID}.unity_federated_catalog.silver.customer_events` AS ev
WHERE ev.event_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
GROUP BY ev.event_date, ev.event_type, ev.workspace_source
ORDER BY ev.event_date DESC, event_count DESC
LIMIT 50;

-- 2. Join remote Databricks Unity Catalog UniForm features with regional GCP Gold orders
SELECT
  g.region,
  ev.loyalty_tier,
  COUNT(DISTINCT g.order_id) AS order_count,
  ROUND(SUM(g.total_usd), 2) AS total_revenue_usd,
  ROUND(AVG(ev.engagement_score), 4) AS avg_engagement_score
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` AS g
INNER JOIN `${PROJECT_ID}.unity_federated_catalog.gold.customer_engagement_uniform` AS ev
  ON g.customer_id = ev.customer_id
WHERE g.order_date >= DATE '2026-10-01'
GROUP BY g.region, ev.loyalty_tier
ORDER BY total_revenue_usd DESC
LIMIT 30;

-- 3. Logical Gold view exposing governed cross-cloud metrics without duplicating Parquet files
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.vw_unity_gcp_cohort_summary` AS
SELECT
  ev.loyalty_tier,
  ev.country_code,
  COUNT(DISTINCT ev.customer_id) AS active_members,
  ROUND(AVG(ev.engagement_score), 4) AS mean_engagement_score
FROM `${PROJECT_ID}.unity_federated_catalog.gold.customer_engagement_uniform` AS ev
WHERE ev.snapshot_date >= DATE '2026-10-01'
GROUP BY ev.loyalty_tier, ev.country_code;
