-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.4 [LIVE-CORE] — Exercise SQL Starter (JSON SEARCH() + Geospatial Distance Serving).
-- TODO 1: Query `${PROJECT_ID}.lakehouse_bronze.orders_raw` filtering with SEARCH(payload_json, '`CAMP-1`')
--         and aggregate matching order_count and gross_revenue_usd per region.
-- TODO 2: Query `${PROJECT_ID}.lakehouse_silver.shipments_geo` and return shipments within 50 km
--         of Des Moines hub POINT(-93.6091 41.5868) using ST_DWITHIN().

SELECT
  'TODO_IMPLEMENT_GOLD_SEARCH_AND_GEO_SERVING' AS exercise_status,
  '${BQ_REGION}' AS target_region;
