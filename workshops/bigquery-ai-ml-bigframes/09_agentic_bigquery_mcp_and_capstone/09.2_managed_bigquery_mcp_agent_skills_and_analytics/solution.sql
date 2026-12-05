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
-- Lesson 09.2 Solution: Read-Only MCP Telemetry Rollup & Error Triage View
-- ============================================================================

-- 1. Agent health summary view (`solution_` prefixed to avoid DDL collision with `demo_`)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_agent_health_view` AS
SELECT
  COALESCE(agent, 'unknown_agent') AS agent_name,
  COUNT(*) AS total_events,
  COUNTIF(UPPER(COALESCE(event_type, '')) LIKE '%ERROR%') AS error_events,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(UPPER(COALESCE(event_type, '')) LIKE '%ERROR%'),
      COUNT(*)
    ) * 100.0,
    2
  ) AS error_rate_pct,
  ROUND(
    AVG(SAFE_CAST(JSON_VALUE(attributes, '$.latency_ms') AS FLOAT64)),
    2
  ) AS avg_latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name;

-- 2. MCP-safe read-only query (`execute_sql_readonly` compatible, <= 20 rows)
SELECT
  agent_name,
  total_events,
  error_events,
  error_rate_pct,
  avg_latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_agent_health_view`
ORDER BY total_events DESC
LIMIT 20;

-- 3. Bounded cross-vertical verification query for Managed MCP smoke checks
SELECT
  customer_tier,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
GROUP BY customer_tier
ORDER BY total_arr_usd DESC
LIMIT 10;
