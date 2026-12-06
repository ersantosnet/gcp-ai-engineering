-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.1 [LIVE-EXTERNAL] — Reference Solution SQL (Pruned AWS Glue Federated Rollup & MV).

-- 1. Partition-pruned, narrow-projection 4-part P.C.N.T query minimizing remote S3 egress
SELECT
  order_region,
  fulfillment_channel,
  COUNT(*) AS order_count,
  ROUND(SUM(net_amount_usd), 2) AS net_revenue_usd
FROM `${PROJECT_ID}.glue_federated_catalog.commerce_db.orders_iceberg`
WHERE order_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
  AND order_status = 'COMPLETED'
GROUP BY order_region, fulfillment_channel
HAVING SUM(net_amount_usd) > 0
ORDER BY net_revenue_usd DESC
LIMIT 50;

-- 2. Regional Materialized View Replica absorbing repeated executive BI scans in ${BQ_REGION}
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.mv_s3_carrier_sla_daily`
OPTIONS (
  enable_refresh = true,
  refresh_interval_minutes = 60,
  max_staleness = INTERVAL '4' HOUR
)
AS
SELECT
  shipment_date,
  carrier_code,
  COUNT(*) AS total_shipments,
  SUM(package_weight_kg) AS total_weight_kg
FROM `${PROJECT_ID}.${BQ_DATASET}.ext_s3_supply_shipments`
GROUP BY shipment_date, carrier_code;
