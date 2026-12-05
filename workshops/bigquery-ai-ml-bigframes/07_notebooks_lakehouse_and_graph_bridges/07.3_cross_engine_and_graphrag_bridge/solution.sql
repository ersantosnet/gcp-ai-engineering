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
-- Lesson 07.3 Solution: Hybrid Vector + ISO GQL GraphRAG Over Carrier-Hub Rings
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Build Solution Carrier Node Table with semantic risk embeddings
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers` AS
WITH memos AS (
  SELECT * FROM UNNEST([
    STRUCT('PacificFreight' AS carrier_id, 'Coastal port chassis and customs clearance backlog risk' AS risk_memo),
    STRUCT('MetroColdChain', 'Cold-chain thermal excursion and bonded customs inspection delays'),
    STRUCT('HeartlandExpress', 'Regional dry-van highway routes with stable on-time SLA'),
    STRUCT('ApexIntermodal', 'Intermodal air-rail hub cross-dock transfers with bonded freight overlap')
  ])
)
SELECT
  carrier_id,
  risk_memo,
  AI.EMBED(risk_memo, endpoint => 'text-embedding-005').result AS memo_embedding
FROM memos;

-- 2. Build Solution Hub Node Table
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_hubs` AS
SELECT
  dest_hub AS hub_id,
  COUNT(*) AS inbound_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_inbound_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY dest_hub;

-- 3. Build Solution Carrier-to-Destination-Hub Edge Table
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_edges` AS
SELECT
  CONCAT(carrier, '__', dest_hub) AS edge_id,
  carrier AS carrier_id,
  dest_hub AS hub_id,
  COUNT(*) AS shipment_count,
  SUM(delay_flag) AS delayed_count
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY carrier, dest_hub;

-- 4. Create Zero-Copy Solution Property Graph
CREATE OR REPLACE PROPERTY GRAPH `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_graph`
  NODE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers` AS Carrier
      KEY (carrier_id)
      LABEL Carrier
      PROPERTIES (carrier_id, risk_memo),
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_hubs` AS Hub
      KEY (hub_id)
      LABEL Hub
      PROPERTIES (hub_id, inbound_shipments, avg_inbound_hours)
  )
  EDGE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_edges` AS DeliversTo
      KEY (edge_id)
      SOURCE KEY (carrier_id) REFERENCES Carrier (carrier_id)
      DESTINATION KEY (hub_id) REFERENCES Hub (hub_id)
      LABEL DELIVERS_TO
      PROPERTIES (edge_id, shipment_count, delayed_count)
  );

-- 5. Hybrid VECTOR_SEARCH + ISO GQL GRAPH_TABLE 2-Hop Shared-Destination Ring Discovery
WITH vector_seeds AS (
  SELECT
    base.carrier_id,
    ROUND(distance, 4) AS cosine_distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers`,
    'memo_embedding',
    (
      SELECT AI.EMBED(
        'thermal excursion customs delay bonded cross-dock risk',
        endpoint => 'text-embedding-005'
      ).result AS embedding
    ),
    top_k => 2,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
)
SELECT
  s.carrier_id AS seed_carrier,
  s.cosine_distance,
  g.shared_dest_hub,
  g.linked_carrier,
  g.combined_delays
FROM vector_seeds AS s
JOIN GRAPH_TABLE(
  `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_graph`
  MATCH (c1:Carrier)-[e1:DELIVERS_TO]->(h:Hub)<-[e2:DELIVERS_TO]-(c2:Carrier)
  WHERE c1.carrier_id != c2.carrier_id
  COLUMNS (
    c1.carrier_id AS src_carrier,
    h.hub_id AS shared_dest_hub,
    c2.carrier_id AS linked_carrier,
    e1.delayed_count + e2.delayed_count AS combined_delays
  )
) AS g
  ON s.carrier_id = g.src_carrier
ORDER BY g.combined_delays DESC, s.cosine_distance ASC
LIMIT 10;
