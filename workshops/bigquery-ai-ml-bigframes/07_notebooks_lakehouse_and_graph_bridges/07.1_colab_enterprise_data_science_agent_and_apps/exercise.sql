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
-- Lesson 07.1 Exercise: Geospatial Hub Clustering & Parameterized Data App Query
-- ============================================================================
-- TODO 1: Create a `solution_logistics_geo_clusters` view over
--         `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments` that builds
--         `ST_GEOGPOINT(origin_lon, origin_lat)` (longitude first!) and computes
--         great-circle distance in km to Chicago O'Hare (`-87.9073, 41.9742`).
-- TODO 2: Run `ST_CLUSTERDBSCAN` over CitiBike stations within `3.0 km` of
--         Times Square (`ST_GEOGPOINT(-73.9855, 40.7580)`) using `ST_DWITHIN`.

SELECT
  origin_hub,
  carrier,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY origin_hub, carrier
ORDER BY avg_transit_hours DESC
LIMIT 10;
