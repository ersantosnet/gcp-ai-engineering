-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 07.1 Demo: Colab Enterprise, Data Science Agent & Geospatial Data Apps
-- Vertical: Logistics Networks & Geospatial Urban Mobility
-- ============================================================================

-- 1. Build a geospatial summary view over logistics_shipments (lon FIRST, then lat!)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_geo_hubs` AS
SELECT
  origin_hub,
  carrier,
  ST_GEOGPOINT(AVG(origin_lon), AVG(origin_lat)) AS hub_point,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY origin_hub, carrier;

-- 2. Compute exact spherical corridor distances (km) between origin hubs and Newark (HUB-EWR)
WITH hub_coords AS (
  SELECT
    origin_hub,
    ST_GEOGPOINT(AVG(origin_lon), AVG(origin_lat)) AS hub_geog,
    COUNT(*) AS shipments,
    ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
    ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
  FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
  GROUP BY origin_hub
),
ewr_anchor AS (
  SELECT ST_GEOGPOINT(-74.1745, 40.6895) AS ewr_geog
)
SELECT
  h.origin_hub,
  h.shipments,
  h.avg_transit_hours,
  h.delay_rate_pct,
  ROUND(ST_DISTANCE(h.hub_geog, a.ewr_geog) / 1000.0, 1) AS distance_to_ewr_km,
  ST_DWITHIN(h.hub_geog, a.ewr_geog, 1500000.0) AS within_1500km_east_corridor
FROM hub_coords AS h
CROSS JOIN ewr_anchor AS a
ORDER BY distance_to_ewr_km ASC;

-- 3. Geospatial density clustering over NYC CitiBike stations (billed to caller `${PROJECT_ID}`)
WITH active_stations AS (
  SELECT
    station_id,
    name AS station_name,
    capacity,
    ST_GEOGPOINT(longitude, latitude) AS station_geog
  FROM `bigquery-public-data.new_york_citibike.citibike_stations`
  WHERE is_installed = TRUE
    AND capacity > 0
    AND latitude BETWEEN 40.5 AND 40.95
    AND longitude BETWEEN -74.25 AND -73.7
),
clustered AS (
  SELECT
    station_id,
    station_name,
    capacity,
    ST_CLUSTERDBSCAN(station_geog, 600.0, 5) OVER () AS geo_cluster_id
  FROM active_stations
)
SELECT
  COALESCE(CAST(geo_cluster_id AS STRING), 'noise') AS cluster_label,
  COUNT(*) AS station_count,
  SUM(capacity) AS total_dock_capacity,
  ROUND(AVG(capacity), 1) AS avg_docks_per_station
FROM clustered
GROUP BY cluster_label
ORDER BY station_count DESC
LIMIT 10;

-- 4. Daily CitiBike mobility baseline from seeded workshop view (Colab Data App trend feed)
SELECT
  trip_date,
  rider_type,
  trip_count,
  avg_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
ORDER BY trip_date DESC, trip_count DESC
LIMIT 10;
