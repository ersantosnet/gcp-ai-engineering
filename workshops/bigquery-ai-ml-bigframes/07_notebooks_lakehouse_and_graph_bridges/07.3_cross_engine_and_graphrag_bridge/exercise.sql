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
-- Lesson 07.3 Exercise: Hybrid Vector + ISO GQL GraphRAG Over Carrier-Hub Rings
-- ============================================================================
-- TODO 1: Create `solution_graph_carriers`, `solution_graph_hubs`, and
--         `solution_graph_edges` tables plus Property Graph `solution_logistics_graph`.
-- TODO 2: Run `VECTOR_SEARCH` over `solution_graph_carriers` (`top_k => 2`) and
--         join against `GRAPH_TABLE(... MATCH ... COLUMNS (...))` (using
--         `FILTER EXISTS` or outer SQL joins rather than correlated `EXISTS`
--         subqueries inside `WHERE`) to surface 2-hop shared-hub delay concentration.

SELECT
  carrier,
  origin_hub,
  dest_hub,
  COUNT(*) AS shipment_count,
  SUM(delay_flag) AS delayed_count
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY carrier, origin_hub, dest_hub
ORDER BY delayed_count DESC
LIMIT 10;
