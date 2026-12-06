-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.1 [LIVE-EXTERNAL] — Borderless Lakehouse: BigQuery Cross-Cloud Connections (GA),
-- AWS Glue Federated Catalog (4-part P.C.N.T), and Cross-Cloud Materialized View Replicas.
-- Regional GCP compute & cache location: ${BQ_REGION} (default: us-central1).
-- External prerequisite: AWS IAM role trust policy, S3 bucket, AWS Glue Iceberg catalog,
-- and regional Secret Manager secret co-located in ${BQ_REGION}.

-- 1. Standalone external Iceberg table via a regional BigQuery Cross-Cloud Connection (GA)
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.ext_s3_supply_shipments`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.aws_s3_cross_cloud_conn`
OPTIONS (
  format = 'ICEBERG',
  uris = ['s3://acme-example-lakehouse-us-east-1/iceberg/supply/shipments/metadata/v1.metadata.json']
);

-- 2. Four-part P.C.N.T query across an AWS Glue federated catalog (CATALOG_TYPE_FEDERATED)
--    Partition filtering + narrow column projection shrink uncached egress before caching engages.
SELECT
  aws_orders.order_region,
  aws_orders.fulfillment_channel,
  COUNT(*) AS order_count,
  ROUND(SUM(aws_orders.net_amount_usd), 2) AS net_revenue_usd,
  ROUND(AVG(aws_orders.net_amount_usd), 2) AS avg_order_value_usd
FROM `${PROJECT_ID}.glue_federated_catalog.commerce_db.orders_iceberg` AS aws_orders
WHERE aws_orders.order_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
  AND aws_orders.order_status = 'COMPLETED'
GROUP BY aws_orders.order_region, aws_orders.fulfillment_channel
ORDER BY net_revenue_usd DESC
LIMIT 50;

-- 3. Join remote AWS Glue Iceberg orders with local us-central1 BigQuery dimensions
--    (BigQuery compute executes inside ${BQ_REGION} with automatic encrypted Lakehouse caching.)
SELECT
  dim.account_segment,
  aws_orders.order_region,
  COUNT(DISTINCT aws_orders.order_id) AS distinct_orders,
  ROUND(SUM(aws_orders.net_amount_usd), 2) AS segment_revenue_usd
FROM `${PROJECT_ID}.glue_federated_catalog.commerce_db.orders_iceberg` AS aws_orders
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS dim
  ON aws_orders.customer_id = dim.customer_id
WHERE aws_orders.order_date >= DATE '2026-10-01'
GROUP BY dim.account_segment, aws_orders.order_region
ORDER BY segment_revenue_usd DESC
LIMIT 25;

-- 4. Full BigQuery AI parity over a Cross-Cloud Connection using canonical gemini-3.8-flash
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.gemini_flash_borderless`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
);

-- 5. Cross-Cloud Materialized View Replica for hot BI reads when Formula #4 exceeds egress cap
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.mv_s3_daily_shipment_summary`
OPTIONS (
  enable_refresh = true,
  refresh_interval_minutes = 60,
  max_staleness = INTERVAL '2' HOUR
)
AS
SELECT
  shipment_date,
  carrier_code,
  COUNT(*) AS shipment_count,
  SUM(package_weight_kg) AS total_weight_kg
FROM `${PROJECT_ID}.${BQ_DATASET}.ext_s3_supply_shipments`
GROUP BY shipment_date, carrier_code;

-- 6. Least-privilege read-only IAM grant on the federated catalog
GRANT `roles/biglake.viewer`
ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
TO 'group:analytics-readers@acme.example.com';
