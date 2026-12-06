-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 06.3: Verified FinOps Attribution Query over `kc_ai_workshop.agent_events`
-- Aggregates Conversational Analytics query volume, bytes billed, estimated on-demand
-- USD spend ($6.25 / TiB), and p95 latency grouped by `ca-bq-job` and `data-agent-id`
-- job labels stored in zero-content telemetry (`metadata_json`).
--
-- Note: Platform administrators can also run equivalent `ca-bq-job` and `data-agent-id`
-- label aggregations inside a dedicated FinOps project against exported regional job
-- history or Cloud Billing export tables. Conversational agents themselves remain
-- restricted to curated tables such as `kc_ai_workshop.agent_events` by `sql_guard`.

SELECT
  COALESCE(
    JSON_VALUE(metadata_json, '$.labels["data-agent-id"]'),
    agent_name
  ) AS data_agent_id,
  COALESCE(
    JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]'),
    'false'
  ) AS ca_bq_job,
  COUNT(*) AS total_events,
  COUNTIF(status = 'OK') AS succeeded_events,
  COUNTIF(status != 'OK') AS error_events,
  SUM(COALESCE(bytes_billed, 0)) AS total_bytes_billed,
  ROUND(
    SAFE_DIVIDE(SUM(COALESCE(bytes_billed, 0)), POW(1024, 4)) * 6.25,
    6
  ) AS est_on_demand_cost_usd,
  APPROX_QUANTILES(latency_ms, 100)[OFFSET(95)] AS p95_latency_ms,
  ROUND(AVG(grounding_score), 3) AS avg_grounding_score
FROM `kc_ai_workshop.agent_events`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]') = 'true'
GROUP BY data_agent_id, ca_bq_job
ORDER BY total_bytes_billed DESC, total_events DESC;
