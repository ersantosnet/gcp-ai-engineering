-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.2: Zero-content FinOps & safety telemetry aggregation over `kc_ai_workshop.agent_events`.
-- Never reads raw user prompts or PII payloads; joins only operational latency, bytes, and grounding metadata.

WITH scoped_events AS (
  SELECT
    DATE(timestamp) AS event_date,
    COALESCE(agent_name, 'unknown_agent') AS agent_name,
    COALESCE(tool_name, 'none') AS tool_name,
    COALESCE(status, 'UNKNOWN') AS status,
    COALESCE(latency_ms, 0) AS latency_ms,
    COALESCE(bytes_billed, 0) AS bytes_billed,
    grounding_score,
    COALESCE(JSON_VALUE(metadata_json, '$.data_agent_id'), 'unassigned') AS data_agent_id,
    SAFE_CAST(JSON_VALUE(metadata_json, '$.prompt_tokens') AS INT64) AS prompt_tokens,
    SAFE_CAST(JSON_VALUE(metadata_json, '$.candidates_tokens') AS INT64) AS candidates_tokens,
    SAFE_CAST(JSON_VALUE(metadata_json, '$.thoughts_tokens') AS INT64) AS thoughts_tokens
  FROM `kc_ai_workshop.agent_events`
  WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
)
SELECT
  event_date,
  agent_name,
  data_agent_id,
  tool_name,
  COUNT(*) AS total_events,
  COUNTIF(status = 'BLOCKED' AND bytes_billed = 0) AS zero_byte_blocks,
  ROUND(SAFE_DIVIDE(COUNTIF(status = 'BLOCKED' AND bytes_billed = 0), COUNT(*)), 4) AS zero_byte_block_rate,
  APPROX_QUANTILES(latency_ms, 100)[OFFSET(50)] AS p50_latency_ms,
  APPROX_QUANTILES(latency_ms, 100)[OFFSET(95)] AS p95_latency_ms,
  ROUND(AVG(grounding_score), 4) AS avg_grounding_score,
  SUM(bytes_billed) AS total_bytes_billed,
  ROUND(SAFE_DIVIDE(SUM(bytes_billed), 1099511627776.0) * 6.25, 6) AS est_bq_scan_usd,
  SUM(COALESCE(prompt_tokens, 0)) AS total_prompt_tokens,
  SUM(COALESCE(candidates_tokens, 0) + COALESCE(thoughts_tokens, 0)) AS total_billable_output_tokens
FROM scoped_events
GROUP BY event_date, agent_name, data_agent_id, tool_name
ORDER BY event_date DESC, est_bq_scan_usd DESC, total_events DESC
LIMIT 100;
