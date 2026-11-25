# Lesson 5.2 — Observability, Cloud Trace, and BigQuery Agent Analytics

**Estimated Time:** 40 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** ~$0.01 (1 live Gemini turn + BigQuery `agent_events` query under 10 MB cap) | **GCP Services:** Cloud Trace, OpenTelemetry, BigQuery Agent Analytics (`agent_events`), Cloud Storage (large payload offload), Looker Studio

## Why This Matters

Once an agent serves production traffic, stdout logs alone cannot explain why P95 latency doubled or which tool call caused a revenue mismatch. Production ADK observability runs across two correlated planes: **Cloud Trace** (OpenTelemetry spans enabled via `--otel_to_cloud` and `AutoTracingPlugin`) for millisecond request waterfalls, and **BigQuery Agent Analytics** (`BigQueryAgentAnalyticsPlugin` streaming to the 17-column `agent_events` table) for SQL-scale latency percentiles, cache hit ratios, and Looker Studio dashboards.

## Learning Objectives

By completing this lesson, you will be able to:

1. Enable OpenTelemetry export with `--otel_to_cloud` (replacing the deprecated legacy Cloud Trace deploy flag) and attach `AutoTracingPlugin()` onto `App(..., plugins=[...])`.
2. Distinguish ADK 2.15 OpenTelemetry GenAI span names (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`) from earlier ADK 1.x span names.
3. Enforce privacy-first span defaults (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`) and understand how `RunConfig(telemetry=TelemetryConfig(...))` differs from `adk telemetry status|disable` (CLI usage analytics only).
4. Query the real 17-column `agent_events` schema in `bigquery_queries.sql` using `APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)]` and correlate rows back to Cloud Trace via `JSON_VALUE(attributes, '$.otel.span_id')`.

## Intuition First

OpenTelemetry spans and BigQuery `agent_events` rows answer complementary questions:

- **Cloud Trace** answers *"Why did this single session take 4.2 seconds?"* by showing the exact parent-child waterfall (`invocation` -> `invoke_agent` -> `generate_content` / `execute_tool`).
- **BigQuery `agent_events`** answers *"Across 10,000 turns this week, what is our P95 tool latency, prompt cache hit rate, and error percentage?"*
- Setting `enable_otel_correlation=True` on `BigQueryLoggerConfig` joins both planes on `trace_id` and `JSON_VALUE(attributes, '$.otel.span_id')`.

```python
# Prompt cache efficiency intuition (4M cached input tokens out of 6.4M total prompt tokens)
cache_hit_ratio_pct = round((4_000_000 / 6_400_000) * 100.0, 2)  # 62.5% cache hit ratio
```

## Architecture

```mermaid
flowchart LR
    App["reference_app/ wrapped in ADK App<br/>plugins=[AutoTracingPlugin(), BigQueryAgentAnalyticsPlugin()]"]
    OTel["Cloud Trace (--otel_to_cloud)<br/>invocation -> invoke_agent -> generate_content / execute_tool"]
    BQ["BigQuery agent_analytics.agent_events<br/>17 cols | PARTITION BY DATE(timestamp)<br/>CLUSTER BY event_type, agent, user_id"]
    GCS["Cloud Storage Offload<br/>(Payloads > 500 KB via gcs_bucket_name)"]
    Looker["BigQuery-Agent-Analytics-SDK<br/>37-Chart Looker Studio Template & SQL"]

    App -->|"ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false"| OTel
    App -->|"Storage Write API (enable_otel_correlation=True)"| BQ
    App -->|"Large Blobs"| GCS
    BQ --> Looker
    OTel -.->|"trace_id + attributes.$.otel.span_id"| BQ
```

## What Changed

Compared to legacy observability scripts (formerly in `modules/module_07_observability_telemetry/`), Lesson 5.2 fixes four real production bugs:

- **Real table name:** Queries `agent_events` (17 columns, `JSON`-typed `latency_ms` and `attributes`) rather than fictional legacy tables.
- **Valid JSON extraction:** Uses `APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)]` instead of invalid `GROUP BY latency_ms`.
- **ADK 2.15 telemetry APIs:** Attaches `AutoTracingPlugin()` on `App(..., plugins=[...])` (never deprecated `Runner(plugins=...)`) and configures `RunConfig(telemetry=TelemetryConfig(genai_semconv_stability_opt_in="experimental"))`.
- **Telemetry disambiguation:** Clarifies that `TelemetryConfig` configures capture mode and OTel GenAI semconv stability (it is **not** a PII redaction filter), and `adk telemetry status|enable|disable` only controls ADK CLI usage metrics.

## Code Walkthrough

### 1. Privacy-First Telemetry & `BigQueryLoggerConfig` (`solution.py`)

```python
def build_privacy_telemetry_config(
    *,
    capture_prompts: bool = False,
    gcs_bucket_name: str | None = None,
) -> dict[str, Any]:
    ...
```

### 2. Verified `agent_events` Latency SQL (`bigquery_queries.sql`)

```sql
SELECT
  agent,
  COUNT(*) AS total_invocations,
  ROUND(SAFE_DIVIDE(COUNTIF(status = 'ERROR'), COUNT(*)) * 100.0, 2) AS error_rate_pct,
  ROUND(APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)], 2) AS p95_latency_ms
FROM `my-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
  AND JSON_VALUE(latency_ms, '$.total_ms') IS NOT NULL
GROUP BY agent
ORDER BY p95_latency_ms DESC;
```

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/demo.py --offline
```

### Live Run (Writes & Queries `agent_events` in BigQuery)

```bash
GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/demo.py
```

Validate `bigquery_queries.sql` with the repository SQL validator:

```bash
python3 tools/bq_dry_run.py --workshop google-adk-agentcli
```

## Break-It

Stage 5 (`run_break_it`) tests two observability hazards:
1. Running `audit_agent_events_sql()` on a legacy query containing `GROUP BY latency_ms` — which fails in BigQuery because `latency_ms` is a `JSON` column in ADK 2.15 rather than a scalar number.
2. Calling `build_privacy_telemetry_config(capture_prompts=True)` to show how leaving `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` enabled exposes raw user prompts in Cloud Trace spans.

## Cost and Cleanup

- **BigQuery Guardrail:** `agent_analytics` tables created by `infra/main.tf` carry a 7-day default table expiration, and live verification queries enforce `maximum_bytes_billed=10_485_760` (10 MB).
- **Large Payload Offload:** Configure `gcs_bucket_name` on `BigQueryLoggerConfig` to automatically offload multimodal payloads above `500 KB` into your 7-day-expiring artifacts bucket.
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_privacy_telemetry_config(...)` and `format_cloud_trace_url(...)` to enforce privacy-first defaults, `enable_otel_correlation=True`, and valid 32-hex OpenTelemetry trace deep links.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson 5.1 — Publish to Gemini Enterprise and Agent Registry](../l05_1_publish_to_gemini_enterprise_and_registry/README.md).
- **Next Lesson:** [Lesson 5.3 — Online Evaluation and Quality Alerts](../l05_3_online_evaluation_and_quality_alerts/README.md).

## Official Documentation

- [ADK Observability Overview](https://adk.dev/observability/)
- [ADK Distributed Traces](https://adk.dev/observability/traces/)
- [ADK Structured Logging](https://adk.dev/observability/logging/)
- [ADK Metrics](https://adk.dev/observability/metrics/)
- [ADK Cloud Trace Integration](https://adk.dev/integrations/cloud-trace/)
- [ADK BigQuery Agent Analytics Plugin](https://adk.dev/integrations/bigquery-agent-analytics/)
- [BigQuery Agent Analytics SDK (Looker Studio & Dashboards)](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK)
- [Agent Platform Observability Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/overview)
- [Agent Platform Traces Guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/traces)

## Go Deeper

- [Observability with OpenTelemetry (Notebook)](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb)
- [Cheatsheet 04 — Observability, `agent_events` SQL, and Traces](../../cheatsheets/04_observability_agent_events_sql_and_traces.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
