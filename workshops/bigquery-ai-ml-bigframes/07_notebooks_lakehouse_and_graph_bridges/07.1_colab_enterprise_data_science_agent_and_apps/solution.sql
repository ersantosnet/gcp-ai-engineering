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
-- Lesson 07.1 Solution: Geospatial Hub Clustering & Parameterized Data App Query
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Create a governed geospatial view measuring hub distance to Chicago (HUB-ORD)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_geo_clusters` AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  carrier,
  transit_hours,
  delay_flag,
  ST_GEOGPOINT(origin_lon, origin_lat) AS origin_geog,
  ROUND(
    ST_DISTANCE(
      ST_GEOGPOINT(origin_lon, origin_lat),
      ST_GEOGPOINT(-87.9073, 41.9742)
    ) / 1000.0,
    1
  ) AS distance_to_ord_km
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`;

-- 2. Summarize carrier delay performance by proximity band to the central Midwest hub
SELECT
  carrier,
  IF(distance_to_ord_km <= 1200.0, 'midwest_core', 'long_haul') AS corridor_band,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_geo_clusters`
GROUP BY carrier, corridor_band
ORDER BY delay_rate_pct DESC, shipment_count DESC
LIMIT 10;

-- 3. Cluster NYC CitiBike stations within 3 km of Times Square using ST_DWITHIN + ST_CLUSTERDBSCAN
WITH midtown_stations AS (
  SELECT
    station_id,
    name AS station_name,
    capacity,
    ST_GEOGPOINT(longitude, latitude) AS station_geog,
    ROUND(
      ST_DISTANCE(
        ST_GEOGPOINT(longitude, latitude),
        ST_GEOGPOINT(-73.9855, 40.7580)
      ),
      1
    ) AS meters_from_times_square
  FROM `bigquery-public-data.new_york_citibike.citibike_stations`
  WHERE is_installed = TRUE
    AND capacity > 0
    AND ST_DWITHIN(
      ST_GEOGPOINT(longitude, latitude),
      ST_GEOGPOINT(-73.9855, 40.7580),
      3000.0
    )
),
clustered AS (
  SELECT
    station_id,
    capacity,
    meters_from_times_square,
    ST_CLUSTERDBSCAN(station_geog, 450.0, 4) OVER () AS geo_cluster_id
  FROM midtown_stations
)
SELECT
  COALESCE(CAST(geo_cluster_id AS STRING), 'unclustered') AS cluster_label,
  COUNT(*) AS station_count,
  SUM(capacity) AS total_docks,
  ROUND(AVG(meters_from_times_square), 1) AS avg_distance_m
FROM clustered
GROUP BY cluster_label
ORDER BY station_count DESC
LIMIT 10;
