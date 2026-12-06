-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.4 [LIVE-CORE] — Gold Serving: Materialized Views, Geospatial & JSON SEARCH INDEX.
-- Writable location: ${BQ_REGION} (default: us-central1).
-- Keep US public `geo_us_boundaries` exploration isolated in location='US' (never cross-join).

-- 1. Incremental Materialized View with Smart Tuning & bounded max_staleness (us-central1)
CREATE MATERIALIZED VIEW IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.mv_regional_orders_serving`
OPTIONS (
  enable_refresh = true,
  refresh_interval_minutes = 30,
  max_staleness = INTERVAL 1 HOUR,
  description = 'Gold serving Materialized View eligible for BigQuery Smart Tuning and BI Engine'
) AS
SELECT
  region,
  channel,
  status,
  COUNT(*) AS order_count,
  SUM(total_usd) AS gross_revenue_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
GROUP BY region, channel, status;

-- 2. Base-table aggregate query eligible for transparent Smart Tuning rewrite onto the MV
SELECT
  region,
  status,
  COUNT(*) AS order_count,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
GROUP BY region, status
ORDER BY gross_revenue_usd DESC
LIMIT 25;

-- 3. Geospatial serving over S2-indexed GEOGRAPHY points and polygons (us-central1)
SELECT
  shipment_id,
  order_id,
  hub_name,
  weight_kg,
  ST_CONTAINS(service_zone, origin_point) AS origin_inside_service_zone,
  ROUND(
    ST_DISTANCE(origin_point, ST_GEOGPOINT(-93.6091, 41.5868)) / 1000.0,
    2
  ) AS distance_from_central_hub_km
FROM `${PROJECT_ID}.lakehouse_silver.shipments_geo`
ORDER BY distance_from_central_hub_km ASC
LIMIT 25;

-- 4. Semi-structured JSON SEARCH INDEX & lexical inverted-index SEARCH() pruning
CREATE SEARCH INDEX IF NOT EXISTS idx_orders_raw_payload
ON `${PROJECT_ID}.lakehouse_bronze.orders_raw` (payload_json);

SELECT
  order_id,
  region,
  status,
  total_usd,
  JSON_VALUE(payload_json, '$.promo') AS promo_code,
  SAFE_CAST(JSON_VALUE(payload_json, '$.items') AS INT64) AS item_count
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE SEARCH(payload_json, '`CAMP-1`')
ORDER BY order_ts DESC
LIMIT 25;
