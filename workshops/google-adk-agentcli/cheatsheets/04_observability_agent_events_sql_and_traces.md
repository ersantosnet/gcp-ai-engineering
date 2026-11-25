# Cheatsheet 04 — Observability, OTel GenAI Spans, `agent_events` SQL & Online Eval

- **Verified Against:** `google-adk==2.15.0` (`google.adk.telemetry`, `BigQueryAgentAnalyticsPlugin`, `AutoTracingPlugin`) & `BigQuery-Agent-Analytics-SDK`
- **Module Covered:** `m05_publish_observe_operate` (`l05_2`–`l05_3`)
- **Companion Navigation:** [Cheatsheets Index](./README.md) | [Lecture 05](../lectures/05_publish_observability_online_eval_and_finops.md) | [Arch 05](../architectures/05_publish_observability_online_eval_finops_and_console_topology.md)

## 1. ADK `2.15.0` OTel GenAI Span Hierarchy & CLI Flags

Enable distributed Cloud Trace export via `--otel_to_cloud` on `adk deploy {agent_engine,cloud_run,gke}`, `adk web`, `adk api_server`, or `get_fast_api_app(..., otel_to_cloud=True)` (and hyphenated `--otel-to-cloud` on `agents-cli playground` / `run`).

```text
invocation                              # Root turn span (session_id, invocation_id, user_id)
└── invoke_agent <agent.name>           # Replaces ADK 1.x agent_run span
    ├── generate_content <model>        # Replaces ADK 1.x call_llm span (tokens, TTFT)
    ├── execute_tool <tool.name>        # BigQuery toolset / MCP / custom function execution
    └── invoke_node <node.name>         # Deterministic ADK 2.15 Workflow node span
```

## 2. Privacy-First Content Capture, `TelemetryConfig` vs. `adk telemetry`

| Mechanism | Scope | Default in ADK `2.15.0` | Production Setting & Caveat |
| :--- | :--- | :--- | :--- |
| `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` | Legacy ADK-owned span attributes (`llm_request` / `llm_response`) | `'true'` (ON!) | **MUST set `false`** in every `.env.example` so legacy spans emit `"{}"` instead of prompt PII. |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | OpenTelemetry GenAI semantic convention spans/events | `NO_CONTENT` | Keep `NO_CONTENT` in prod (accepted: `NO_CONTENT`, `EVENT_ONLY`, `SPAN_ONLY`, `SPAN_AND_EVENT`). |
| `RunConfig(telemetry=TelemetryConfig(...))` | Per-invocation capture mode & semconv opt-ins (`frozen=True, extra='forbid'`) | `None` (inherits env) | Controls capture/semconv opt-ins ONLY — it is **NOT** PII redaction! Lock to env via `ADK_TELEMETRY_IGNORE_RUN_CONFIG=true`. |
| `adk telemetry status \| enable \| disable` | **ADK CLI usage analytics only** | Opt-in / configurable | Completely unrelated to OpenTelemetry agent tracing or Cloud Trace export. |
| `AutoTracingPlugin(...)` | Automatic Python function/coroutine child spans | Opt-in (`plugins=[...]`) | Keyword-only args: `(*, name='AutoTracingPlugin', extra_scope_prefixes=(), tracer=None, max_repr_len=4096, max_recorded_yields=16, max_walk_depth=30)`. |

```python
from google.adk.agents.run_config import RunConfig
from google.adk.telemetry import TelemetryConfig

run_cfg = RunConfig(
    max_llm_calls=12,
    telemetry=TelemetryConfig(
        genai_semconv_stability_opt_in="experimental",
        capture_message_content="NO_CONTENT",
    ),
)
```

## 3. `BigQueryAgentAnalyticsPlugin` & 17-Column `agent_events` Schema

`BigQueryAgentAnalyticsPlugin` streams rows asynchronously via BigQuery Storage Write API + PyArrow into `agent_events` (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`). Because `enable_otel_correlation` defaults to **`False`**, always set `enable_otel_correlation=True` to populate `trace_id`/`span_id` for Cloud Trace deep links, and set `gcs_bucket_name` to offload payloads `> 500 KB`.

```python
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)

analytics_plugin = BigQueryAgentAnalyticsPlugin(
    project_id=os.environ["GOOGLE_CLOUD_PROJECT"],
    dataset_id="agent_analytics",
    table_id="agent_events",
    config=BigQueryLoggerConfig(
        create_views=True,
        enable_otel_correlation=True,
        gcs_bucket_name=os.getenv("ADK_ANALYTICS_OFFLOAD_BUCKET"),
    ),
)
```

| Column Group | Canonical Columns (`agent_events` — 17 columns total) |
| :--- | :--- |
| **Event Identity & Time** | `timestamp` (`TIMESTAMP`), `event_id` (`STRING`), `event_type` (`STRING`), `agent` (`STRING`) |
| **Session & OTel Keys** | `session_id`, `invocation_id`, `user_id`, `trace_id`, `span_id`, `parent_span_id` |
| **Payload & Telemetry** | `content` (`JSON`), `content_parts` (`ARRAY<STRUCT<...>>`), `attributes` (`JSON`), `latency_ms` (`JSON`: `$.total_ms`, `$.time_to_first_token_ms`) |
| **Outcome & Truncation** | `status` (`'OK'` / `'ERROR'`), `error_message` (`STRING`), `is_truncated` (`BOOLEAN`) |

## 4. Four Copy-Pasteable BigQuery SQL Queries Over `agent_events`

### Query A — P95 Total Latency, TTFT & Error Rate by Agent (`APPROX_QUANTILES`)

```sql
SELECT
  agent,
  COUNT(*) AS llm_events,
  ROUND(APPROX_QUANTILES(SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(50)], 1) AS p50_ms,
  ROUND(APPROX_QUANTILES(SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)], 1) AS p95_ms,
  ROUND(APPROX_QUANTILES(SAFE_CAST(JSON_VALUE(latency_ms, '$.time_to_first_token_ms') AS FLOAT64), 100)[OFFSET(95)], 1) AS p95_ttft_ms,
  ROUND(100.0 * COUNTIF(status = 'ERROR') / COUNT(*), 2) AS error_rate_pct
FROM `agent_analytics.agent_events`
WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  AND event_type = 'LLM_RESPONSE'
GROUP BY agent
ORDER BY p95_ms DESC;
```

### Query B — Deduplicated Per-Invocation Turn Rollup with Cloud Trace Deep Link

```sql
WITH dedup AS (
  SELECT * EXCEPT (rn)
  FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY timestamp DESC) AS rn
    FROM `agent_analytics.agent_events`
    WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  )
  WHERE rn = 1
)
SELECT
  invocation_id,
  ANY_VALUE(session_id) AS session_id,
  ANY_VALUE(trace_id) AS trace_id,
  MIN(timestamp) AS started_at,
  SUM(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.prompt_token_count') AS INT64)) AS input_tokens,
  SUM(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.candidates_token_count') AS INT64)) AS output_tokens,
  COUNTIF(status = 'ERROR') AS error_events
FROM dedup
GROUP BY invocation_id
ORDER BY started_at DESC
LIMIT 50;
```

### Query C — Top Failing Tools & Error Messages

```sql
SELECT
  JSON_VALUE(attributes, '$.tool_name') AS tool_name,
  COUNT(*) AS total_calls,
  COUNTIF(status = 'ERROR') AS failed_calls,
  ROUND(100.0 * COUNTIF(status = 'ERROR') / COUNT(*), 2) AS failure_pct,
  ARRAY_AGG(DISTINCT error_message IGNORE NULLS LIMIT 3) AS sample_errors
FROM `agent_analytics.agent_events`
WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  AND event_type IN ('TOOL_COMPLETED', 'TOOL_ERROR')
GROUP BY tool_name
HAVING failed_calls > 0
ORDER BY failed_calls DESC;
```

### Query D — Prompt Cache Hit Ratio (`cached_content_token_count`)

```sql
SELECT
  DATE(timestamp) AS event_date,
  agent,
  SUM(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.prompt_token_count') AS INT64)) AS prompt_tokens,
  SUM(COALESCE(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.cached_content_token_count') AS INT64), 0)) AS cached_tokens,
  ROUND(
    100.0 * SAFE_DIVIDE(
      SUM(COALESCE(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.cached_content_token_count') AS INT64), 0)),
      SUM(SAFE_CAST(JSON_VALUE(attributes, '$.usage_metadata.prompt_token_count') AS INT64))
    ),
    2
  ) AS cache_hit_pct
FROM `agent_analytics.agent_events`
WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
  AND event_type = 'LLM_RESPONSE'
GROUP BY event_date, agent
ORDER BY event_date DESC;
```

## 5. Continuous Online Evaluation & Cloud Monitoring Alert Policy

`OnlineEvaluatorService` samples production traces every ~10 minutes (`5%` stratified sampling costs `\$30/mo` at `100k` turns vs. `\$600/mo` at `100%`, with `±1.4%` worst-case 95% CI) and emits `aiplatform.googleapis.com/online_evaluator/scores`:

```yaml
displayName: "TheLook Stage 4 — Online Eval Task Success Drop (< 0.85)"
combiner: OR
conditions:
  - displayName: "MULTI_TURN_TASK_SUCCESS mean below 0.85 for 30m"
    conditionThreshold:
      filter: >-
        metric.type="aiplatform.googleapis.com/online_evaluator/scores"
        AND metric.labels.metric_name="MULTI_TURN_TASK_SUCCESS"
      comparison: COMPARISON_LT
      thresholdValue: 0.85
      duration: "1800s"
      aggregations:
        - alignmentPeriod: "600s"
          perSeriesAligner: ALIGN_MEAN
```

Pair with the read-only [`BigQuery-Agent-Analytics-SDK`](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK) for its `37`-chart Looker Studio template, Looker Block, and Streamlit/Grafana dashboards.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
