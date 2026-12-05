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
-- Lesson 09.2 Exercise: Read-Only MCP Telemetry Rollup & Error Triage View
-- ============================================================================
-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_agent_health_view` aggregating
--         `agent_events` by `agent` with total events, error events (`event_type LIKE '%ERROR%'`),
--         and average extracted `latency_ms` from `attributes` JSON.
-- TODO 2: Write an MCP-safe read-only query (`LIMIT 20`, no DDL/DML, no GQL) returning
--         per-agent error rates ordered by `total_events DESC`.

SELECT
  agent,
  event_type,
  COUNT(*) AS event_count
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent, event_type
ORDER BY event_count DESC
LIMIT 20;
