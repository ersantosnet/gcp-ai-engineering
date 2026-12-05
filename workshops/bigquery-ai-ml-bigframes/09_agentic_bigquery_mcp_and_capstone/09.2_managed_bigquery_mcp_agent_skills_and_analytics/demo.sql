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
-- Lesson 09.2 Demo: Managed BigQuery MCP, Agent Skills & Agent Analytics
-- Vertical: Cross-Industry Agent Platform Telemetry (`agent_events`,
--           `support_tickets`, `INFORMATION_SCHEMA.JOBS`)
-- ============================================================================

-- 1. Create a curated BigQuery Agent Analytics telemetry rollup view (`demo_` prefixed)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_agent_telemetry_summary` AS
SELECT
  COALESCE(agent, 'unknown_agent') AS agent_name,
  COALESCE(event_type, 'UNKNOWN') AS event_type,
  COUNT(*) AS event_count,
  COUNT(DISTINCT session_id) AS unique_sessions,
  MIN(timestamp) AS first_seen_ts,
  MAX(timestamp) AS last_seen_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name, event_type;

-- 2. MCP-safe read-only query (`execute_sql_readonly`: bounded <= 25 rows, no DDL/DML/GQL)
SELECT
  agent_name,
  event_type,
  event_count,
  unique_sessions,
  last_seen_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_agent_telemetry_summary`
ORDER BY event_count DESC
LIMIT 25;

-- 3. Causal trace reconstruction by session & trace_id (Storage Write API gRPC schema)
SELECT
  session_id,
  trace_id,
  event_type,
  agent,
  timestamp,
  JSON_VALUE(attributes, '$.tool_name') AS tool_name,
  SAFE_CAST(JSON_VALUE(attributes, '$.latency_ms') AS FLOAT64) AS latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
ORDER BY timestamp DESC
LIMIT 25;

-- 4. MCP-safe bounded cross-vertical catalog query (stays far below 3,000-row cap)
SELECT
  product_area,
  customer_tier,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
GROUP BY product_area, customer_tier
ORDER BY total_arr_usd DESC
LIMIT 20;
