-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.4 [LIVE-CORE] — Reference Solution SQL (JSON SEARCH() + Geospatial ST_DWITHIN Serving).
-- Writable location: ${BQ_REGION} (default: us-central1).

-- 1. Promo-filtered regional rollup accelerated by JSON SEARCH INDEX
SELECT
  region,
  JSON_VALUE(payload_json, '$.promo') AS promo_code,
  COUNT(*) AS matching_orders,
  ROUND(SUM(total_usd), 2) AS promo_revenue_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE SEARCH(payload_json, '`CAMP-1`')
GROUP BY region, promo_code
ORDER BY promo_revenue_usd DESC
LIMIT 25;

-- 2. Spatial radius query accelerated by native S2 GEOGRAPHY indexing
SELECT
  shipment_id,
  order_id,
  hub_name,
  weight_kg,
  ST_CONTAINS(service_zone, origin_point) AS inside_zone,
  ROUND(ST_DISTANCE(origin_point, ST_GEOGPOINT(-93.6091, 41.5868)) / 1000.0, 2) AS distance_km
FROM `${PROJECT_ID}.lakehouse_silver.shipments_geo`
WHERE ST_DWITHIN(origin_point, ST_GEOGPOINT(-93.6091, 41.5868), 50000.0)
ORDER BY distance_km ASC
LIMIT 25;
