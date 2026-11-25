-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- Licensed under the Apache License, Version 2.0
--
-- Production BigQuery Agent Analytics Queries for the 17-column `agent_events` schema
-- written by ADK 2.15 `BigQueryAgentAnalyticsPlugin` (`table_id="agent_events"`).
-- Replace `my-project-id` with your active Google Cloud project ID when running in BigQuery Studio.

-- Query 1: Invocation P50 / P95 / P99 Latency & Error Rate by Agent (Last 7 Days)
-- Note: `latency_ms` is JSON-typed in ADK 2.15; extract `$.total_ms` as FLOAT64 before computing percentiles.
SELECT
  agent,
  COUNT(*) AS total_invocations,
  COUNTIF(status = 'ERROR') AS error_invocations,
  ROUND(SAFE_DIVIDE(COUNTIF(status = 'ERROR'), COUNT(*)) * 100.0, 2) AS error_rate_pct,
  ROUND(APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(50)], 2) AS p50_latency_ms,
  ROUND(APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)], 2) AS p95_latency_ms,
  ROUND(APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(99)], 2) AS p99_latency_ms
FROM `my-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
  AND event_type IN ('INVOCATION_COMPLETED', 'INVOCATION_ERROR', 'LLM_RESPONSE')
  AND JSON_VALUE(latency_ms, '$.total_ms') IS NOT NULL
GROUP BY agent
ORDER BY p95_latency_ms DESC;

-- Query 2: Token Usage, Prompt Cache Hit Ratio & Thinking Tokens by Model (`LLM_RESPONSE`)
-- Supports GA Gemini 3 / 4 series models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`).
SELECT
  COALESCE(
    JSON_VALUE(attributes, '$.model_version'),
    JSON_VALUE(attributes, '$.model'),
    'unknown_model'
  ) AS model_name,
  COUNT(*) AS llm_calls,
  SUM(COALESCE(CAST(JSON_VALUE(content, '$.usage.prompt') AS INT64), 0)) AS prompt_tokens,
  SUM(COALESCE(CAST(JSON_VALUE(content, '$.usage.completion') AS INT64), 0)) AS completion_tokens,
  SUM(COALESCE(CAST(JSON_VALUE(attributes, '$.usage_metadata.cached_content_token_count') AS INT64), 0)) AS cached_input_tokens,
  SUM(COALESCE(CAST(JSON_VALUE(attributes, '$.usage_metadata.thoughts_token_count') AS INT64), 0)) AS thoughts_tokens,
  ROUND(
    SAFE_DIVIDE(
      SUM(COALESCE(CAST(JSON_VALUE(attributes, '$.usage_metadata.cached_content_token_count') AS INT64), 0)),
      NULLIF(SUM(COALESCE(CAST(JSON_VALUE(content, '$.usage.prompt') AS INT64), 0)), 0)
    ) * 100.0,
    2
  ) AS cache_hit_ratio_pct
FROM `my-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
  AND event_type = 'LLM_RESPONSE'
GROUP BY model_name
ORDER BY prompt_tokens DESC;

-- Query 3: Tool Reliability & P95 Latency Breakdown (`TOOL_COMPLETED` / `TOOL_ERROR`)
SELECT
  COALESCE(JSON_VALUE(content, '$.tool'), 'unknown_tool') AS tool_name,
  COUNT(*) AS tool_executions,
  COUNTIF(event_type = 'TOOL_ERROR' OR status = 'ERROR') AS failed_executions,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(event_type = 'TOOL_ERROR' OR status = 'ERROR'),
      COUNT(*)
    ) * 100.0,
    2
  ) AS failure_rate_pct,
  ROUND(
    APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)],
    2
  ) AS p95_tool_latency_ms
FROM `my-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
  AND event_type IN ('TOOL_COMPLETED', 'TOOL_ERROR')
GROUP BY tool_name
ORDER BY failed_executions DESC, p95_tool_latency_ms DESC;

-- Query 4: Cloud Trace & OpenTelemetry Span Correlation (`enable_otel_correlation=True`)
SELECT
  timestamp,
  agent,
  session_id,
  invocation_id,
  trace_id,
  JSON_VALUE(attributes, '$.otel.span_id') AS otel_span_id,
  CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64) AS total_latency_ms,
  status,
  error_message,
  CONCAT(
    'https://console.cloud.google.com/traces/explorer;traceId=',
    trace_id,
    '?project=my-project-id'
  ) AS cloud_trace_url
FROM `my-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
  AND trace_id IS NOT NULL
ORDER BY timestamp DESC
LIMIT 50;
