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
-- Lesson 07.3 Demo: Cross-Engine Routing & Hybrid Vector + ISO GQL GraphRAG
-- Vertical: Logistics Anti-Fraud Entity Graphs (`logistics_shipments`)
-- Note: Execute ISO GQL via BigQuery client or `%%bigquery --graph`
--       (Managed BigQuery MCP `execute_sql_readonly` does not support GQL).
-- ============================================================================

-- 1. Build Carrier Node Table with live text-embedding-005 risk memo vectors
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers` AS
WITH carrier_memos AS (
  SELECT * FROM UNNEST([
    STRUCT(
      'PacificFreight' AS carrier_id,
      'West Coast Intermodal' AS fleet_profile,
      'Repeated bonded customs holds and port chassis bottlenecks reported at coastal freight transfer hubs.' AS risk_memo
    ),
    STRUCT(
      'MetroColdChain',
      'Refrigerated Pharmaceutical Logistics',
      'Temperature-controlled cold chain containers experienced reefer customs inspection delays and shared broker handoffs.'
    ),
    STRUCT(
      'HeartlandExpress',
      'Midwest Dry Van Regional',
      'Standard regional dry-van linehaul with predictable dock turnarounds and low customs exposure.'
    ),
    STRUCT(
      'ApexIntermodal',
      'National Rail and Air Freight',
      'High-value multimodal freight transfers sharing cross-dock terminals with bonded customs carriers.'
    )
  ])
)
SELECT
  carrier_id,
  fleet_profile,
  risk_memo,
  AI.EMBED(risk_memo, endpoint => 'text-embedding-005').result AS memo_embedding
FROM carrier_memos;

-- 2. Build Hub Node Table directly from seeded logistics_shipments
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_hubs` AS
SELECT
  origin_hub AS hub_id,
  COUNT(*) AS outbound_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_outbound_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY origin_hub;

-- 3. Build Carrier-to-Hub Edge Table aggregating lane delay telemetry
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carrier_hub_edges` AS
SELECT
  CONCAT(carrier, '__', origin_hub) AS edge_id,
  carrier AS carrier_id,
  origin_hub AS hub_id,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  SUM(delay_flag) AS delayed_count
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY carrier, origin_hub;

-- 4. Create Zero-Copy BigQuery Property Graph over Node & Edge Tables
CREATE OR REPLACE PROPERTY GRAPH `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_fraud_graph`
  NODE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers` AS Carrier
      KEY (carrier_id)
      LABEL Carrier
      PROPERTIES (carrier_id, fleet_profile, risk_memo),
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_hubs` AS Hub
      KEY (hub_id)
      LABEL Hub
      PROPERTIES (hub_id, outbound_shipments, avg_outbound_hours)
  )
  EDGE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carrier_hub_edges` AS ShipsThrough
      KEY (edge_id)
      SOURCE KEY (carrier_id) REFERENCES Carrier (carrier_id)
      DESTINATION KEY (hub_id) REFERENCES Hub (hub_id)
      LABEL SHIPS_THROUGH
      PROPERTIES (edge_id, shipment_count, avg_transit_hours, delayed_count)
  );

-- 5. Hybrid GraphRAG: VECTOR_SEARCH semantic seeds -> ISO GQL GRAPH_TABLE 2-hop expansion -> AI.GENERATE
WITH semantic_seeds AS (
  SELECT
    base.carrier_id,
    base.risk_memo,
    ROUND(distance, 4) AS cosine_distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers`,
    'memo_embedding',
    (
      SELECT AI.EMBED(
        'bonded customs hold delays and cold chain broker risk',
        endpoint => 'text-embedding-005'
      ).result AS embedding
    ),
    top_k => 2,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
),
two_hop_rings AS (
  SELECT
    s.carrier_id AS seed_carrier,
    s.cosine_distance,
    g.shared_hub,
    g.counterparty_carrier,
    g.combined_delayed_count
  FROM semantic_seeds AS s
  JOIN GRAPH_TABLE(
    `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_fraud_graph`
    MATCH (c1:Carrier)-[e1:SHIPS_THROUGH]->(h:Hub)<-[e2:SHIPS_THROUGH]-(c2:Carrier)
    WHERE c1.carrier_id != c2.carrier_id
    COLUMNS (
      c1.carrier_id AS src_carrier,
      h.hub_id AS shared_hub,
      c2.carrier_id AS counterparty_carrier,
      e1.delayed_count + e2.delayed_count AS combined_delayed_count
    )
  ) AS g
    ON s.carrier_id = g.src_carrier
  ORDER BY g.combined_delayed_count DESC, s.cosine_distance ASC
  LIMIT 8
),
graph_context AS (
  SELECT
    STRING_AGG(
      CONCAT(
        seed_carrier,
        ' (dist=', CAST(cosine_distance AS STRING), ') --[SHIPS_THROUGH]--> ',
        shared_hub,
        ' <--[SHIPS_THROUGH]-- ',
        counterparty_carrier,
        ' (combined_delays=', CAST(combined_delayed_count AS STRING), ')'
      ),
      '\n'
    ) AS subgraph_paths
  FROM two_hop_rings
)
SELECT
  subgraph_paths,
  AI.GENERATE(
    CONCAT(
      'You are a Logistics Risk Analyst. Using ONLY these 2-hop graph paths, summarize the top shared-hub concentration risk in two sentences:\n',
      subgraph_paths
    ),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 128}}'
  ).result AS graphrag_risk_brief
FROM graph_context;
