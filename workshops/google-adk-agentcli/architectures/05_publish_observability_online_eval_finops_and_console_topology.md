# Architecture 05 — Enterprise Publishing, Observability, Online Eval, FinOps & Ops Console

- **Module Alignment:** `m05_publish_observe_operate` (`l05_1`–`l05_5`) + `console/` (Ops Console on `127.0.0.1:8087`)
- **CLI & SDK Versions:** `google-agents-cli==1.15.0` + `google-adk==2.15.0`
- **Companion Navigation:** [Track Blueprint](./00_agentcli_track_blueprint.md) | [Lecture 05](../lectures/05_publish_observability_online_eval_and_finops.md) | [Cheatsheet 04](../cheatsheets/04_observability_agent_events_sql_and_traces.md) | [Cheatsheet 05](../cheatsheets/05_finops_billing_exports_budgets_and_teardown.md) | [Slide Deck 03](../slides/03_publish_observability_finops_and_ops_console_deck.md)

## Architectural Context & Constraints

Deploying an agent endpoint solves only Day-1 delivery. Day-2 operations demand four tightly integrated planes: (1) **Enterprise Discovery & Fleet Publishing** into Gemini Enterprise (`agents-cli publish gemini --gemini-app-id`) and Agent Registry, (2) **Dual-Plane Observability** pairing OpenTelemetry GenAI distributed traces in Cloud Trace with append-only analytical telemetry in BigQuery `agent_events`, (3) **Continuous Online Evaluation & Alerting** catching silent prompt or data drift over production traffic, and (4) **FinOps Attribution & Ops Console Visibility** uniting Cloud Billing Detailed and Preview FOCUS exports with live deployment status on `127.0.0.1:8087`.

Five verified ADK `2.15.0` / `agents-cli==1.15.0` architectural contracts govern Module 05:

1. **Primary `publish gemini` CLI Surface (`1.15.0`):** Use `agents-cli publish gemini --gemini-app-id <APP_ID> --registration-type [adk|a2a]` (`GEMINI_APP_ID` env var; hidden backwards-compatible aliases `publish gemini-enterprise` and `--gemini-enterprise-app-id` remain supported for existing scripts). ADK mode registers `:streamQuery` via `--agent-runtime-id` (`deployment_metadata.json`); A2A mode registers `--agent-card-url` (`/.well-known/agent-card.json`) with `roles/run.invoker` IAM grants. Agent Registry automatically discovers Agent Runtime engines, Cloud Run services labeled `--functional-type`, and GKE workloads annotated `registry.gke.io/functional-type`.
2. **ADK `2.15.0` OTel GenAI Spans & Privacy Defaults:** Enabling `--otel_to_cloud` exports standard OpenTelemetry GenAI spans: `invocation` -> `invoke_agent <agent.name>` -> `generate_content <model>` / `execute_tool <tool.name>` / `invoke_node <node.name>` (replacing earlier ADK 1.x `agent_run` / `call_llm` names). `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` prevents raw prompts from entering legacy spans, while `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` defaults to `NO_CONTENT`. `RunConfig(telemetry=TelemetryConfig(...))` controls per-run capture and semconv opt-in (it is NOT PII redaction), whereas `adk telemetry status|enable|disable` toggles CLI usage metrics only.
3. **Correlated 17-Column BigQuery `agent_events`:** `BigQueryAgentAnalyticsPlugin` streams events via BigQuery Storage Write API + PyArrow into `agent_events` (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`). Because `BigQueryLoggerConfig.enable_otel_correlation` defaults to `False`, production apps MUST set `enable_otel_correlation=True` to populate `trace_id`/`span_id` for Cloud Trace deep links, and set `gcs_bucket_name` to offload payloads `> 500 KB`.
4. **Stratified Online Evaluation (`OnlineEvaluatorService`):** Sampling `5%` of `100,000` monthly turns across 2 AutoRaters on a 10-minute loop costs `\$30/month` vs. `\$600/month` at `100%` (`95.0%` savings, `±1.4%` worst-case 95% CI) and publishes `aiplatform.googleapis.com/online_evaluator/scores` to Cloud Monitoring alert policies.
5. **Cloud Billing Attribution & Loopback Ops Console:** Query `gcp_billing_export_resource_v1_*` (`LEFT JOIN UNNEST(labels)`) or optional Preview FOCUS `gcp_billing_export_focus_*` (`UNNEST(x_Labels)`, 2-year free storage TTL), falling back cleanly to the synthetic billing exports in `data/` when learners lack Billing Admin IAM. The Stage 4 Ops Console (`console/`, built on `get_fast_api_app`) binds strictly to `127.0.0.1:8087`, renders inline status banners (`role="status"`/`role="alert"`) with zero native browser dialogs, and surfaces deployment status, eval scores, trace links, and cost per agent.

## Primary System Topology

```mermaid
flowchart TD
    APP["Deployed reference_app/<br/>Agent Runtime / Cloud Run / GKE"]

    subgraph PUB["Enterprise Publishing & Discovery Plane"]
        GE["Gemini Enterprise<br/>agents-cli publish gemini --gemini-app-id<br/>(--registration-type adk | a2a)"]
        REG["Agent Registry<br/>Auto-Registration & Fleet URNs"]
    end

    subgraph OBS["Dual-Plane Observability (Privacy-First)"]
        OTEL["Cloud Trace (--otel_to_cloud + AutoTracingPlugin)<br/>invocation -> invoke_agent -> generate_content / execute_tool"]
        BQ["BigQueryAgentAnalyticsPlugin (Storage Write API)<br/>17-col agent_events (enable_otel_correlation=True)"]
        GCS["GCS Payload Offload<br/>(Multimodal & >500 KB artifacts)"]
    end

    subgraph QUAL["Continuous Quality Plane"]
        ONL["OnlineEvaluatorService (10-min loop, 5% sample)<br/>aiplatform.googleapis.com/online_evaluator/scores"]
        MON["Cloud Monitoring Quality Alerts<br/>& Loss Cluster Triage"]
    end

    subgraph FIN["FinOps & Ops Console Plane"]
        BILL["Cloud Billing BigQuery Export<br/>Detailed resource_v1 & Preview FOCUS (or data/ synthetic)"]
        CON["Ops Console (console/)<br/>get_fast_api_app on 127.0.0.1:8087<br/>Status | Evals | Trace Links | Cost"]
    end

    APP --> GE
    APP --> REG
    APP --> OTEL
    APP --> BQ
    BQ --> GCS
    OTEL --> ONL --> MON
    OTEL --> CON
    BQ --> CON
    MON --> CON
    BILL --> CON
    REG --> CON
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant User as Enterprise User (Gemini Enterprise)
    participant App as Deployed reference_app/
    participant Trace as Cloud Trace (OTel GenAI)
    participant BQ as BigQuery (agent_events)
    participant Eval as OnlineEvaluatorService (10-min)
    participant Ops as Ops Console (127.0.0.1:8087)

    User->>App: Invoke published TheLook Analyst (:streamQuery or A2A)
    App->>Trace: Export invocation -> invoke_agent -> generate_content / execute_tool
    App->>BQ: Stream 17-col event rows with matching trace_id & span_id
    App-->>User: Grounded TheLook KPI answer
    Eval->>Trace: Sample 5% of recent completed traces every 10 minutes
    Eval->>Eval: Grade MULTI_TURN_TASK_SUCCESS & TOOL_USE_QUALITY
    Eval-->>Ops: Emit aiplatform.googleapis.com/online_evaluator/scores alert if < 0.85
    Ops->>BQ: Query APPROX_QUANTILES p95 latency, error rate & billing cost by label
    Ops-->>Ops: Render unified status, eval, trace URL & FinOps view (zero alerts/popups)
```

## Key Trade-Offs & Alternatives Matrix

| Day-2 Ops Axis | Recommended Production Pattern | Alternative | Trade-Off Analysis |
| :--- | :--- | :--- | :--- |
| **Publishing registration** | `publish gemini --registration-type adk` (Agent Runtime) or `a2a` (Cloud Run/GKE) | Manual console click-ops registration | CLI registration reads `deployment_metadata.json`, enforces repeatable `--gemini-app-id` bindings, and integrates into release pipelines. |
| **Trace vs. BigQuery analytics** | Both (`--otel_to_cloud` + `BigQueryAgentAnalyticsPlugin` correlated via `trace_id`) | Cloud Trace alone | Trace excels at single-request waterfall debugging; `agent_events` enables SQL `APPROX_QUANTILES` P95, cohort error-rate rollups, and Looker Studio dashboards. |
| **Online evaluation sampling** | `5%` stratified sampling (`\$30/mo` at `100k` turns, `±1.4%` CI) | `100%` grading (`\$600/mo`) | `5%` cuts grading spend by `95%` while maintaining tight confidence bounds for 10-minute drift alerting. |
| **Billing export table** | Detailed `gcp_billing_export_resource_v1_*` + optional Preview FOCUS `gcp_billing_export_focus_*` | Standard export (`gcp_billing_export_v1_*`) | Standard omits `resource.name`; Detailed adds resource-level attribution, and Preview FOCUS adds normalized multi-cloud columns (`x_Labels`) with 2-year free storage TTL. |
| **Ops Console UX & binding** | FastAPI `get_fast_api_app` on `127.0.0.1:8087` with inline banners | Binding `0.0.0.0` or using browser `alert()` dialogs | Loopback supports automatic Cloudtop VS Code port forwarding securely; inline banners stay accessible and testable via `TestClient`. |

## ADK `2.15.0` OpenTelemetry GenAI Span Hierarchy & Ops Console Views

ADK `2.15.0` emits spans conforming to the OpenTelemetry GenAI semantic conventions (replacing earlier ADK 1.x `agent_run` and `call_llm` names). Correlating `trace_id` and `span_id` across Cloud Trace and BigQuery `agent_events` lets operators jump directly from an aggregated p95 latency regression in the Ops Console to the exact slow span waterfall:

| Span Hierarchy Level | ADK `2.15.0` Span Pattern | Key Attributes & Correlation |
| :--- | :--- | :--- |
| **Root Turn** | `invocation` | Carries `session_id`, `invocation_id`, `user_id`, and overall wall-clock turn latency |
| **Agent Execution** | `invoke_agent <agent.name>` | Scopes root or sub-agent execution; replaces ADK 1.x `agent_run` |
| **Model Inference** | `generate_content <model>` | Records model ID (`gemini-3.8-flash`), input/output/cached tokens, and TTFT; replaces ADK 1.x `call_llm` |
| **Tool & Workflow Calls** | `execute_tool <tool.name>` / `invoke_node <node.name>` | Tracks BigQuery toolset latency, error status, and workflow node transitions |

### Ops Console (`workshops/google-adk-agentcli/console/`) Architecture Contract

| View / Route | Data Source (Live Mode) | Data Source (`--offline` / No Billing Admin) | UI Safety Invariant |
| :--- | :--- | :--- | :--- |
| **Deployment Status** | `deployment_metadata.json` + Agent Runtime / Cloud Run APIs | Deterministic local manifest & fixture status | Bound strictly to `127.0.0.1:8087` via `get_fast_api_app` |
| **Evaluation Scores** | Latest `artifacts/grade_results/*.json` & Online Eval scores | Seeded offline `grade_results` baseline | Highlights `--fail-under` breaches with inline `role="alert"` banners |
| **Trace Deep Links** | Cloud Trace URLs built from `agent_events.trace_id` | Local trace fixture links | Zero native browser dialogs (`alert`/`confirm`/`prompt`) |
| **FinOps Attribution** | BigQuery `gcp_billing_export_resource_v1_*` / Preview `focus_*` | `data/synthetic_billing_export_{detailed.json,focus.csv}` | Separates Standard, Flex `global`, cached tokens, and `\$0.30/GiB-mo` storage |

### Correlated Telemetry & Analytics Plugin Wiring (`google-adk==2.15.0`)

```python
from google.adk.apps import App
from google.adk.plugins import AutoTracingPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)

bq_plugin = BigQueryAgentAnalyticsPlugin(
    project_id=os.environ["GOOGLE_CLOUD_PROJECT"],
    dataset_id="agent_analytics",
    table_id="agent_events",
    config=BigQueryLoggerConfig(
        create_views=True,
        enable_otel_correlation=True,
        gcs_bucket_name=os.getenv("ADK_ANALYTICS_OFFLOAD_BUCKET"),
    ),
)
app = App(name="thelook_analyst", root_agent=root_agent, plugins=[AutoTracingPlugin(), bq_plugin])
```

## Production Guardrails & Anti-Patterns

- **Enable Trace Correlation Explicitly:** Always instantiate `BigQueryLoggerConfig(table_id="agent_events", create_views=True, enable_otel_correlation=True, gcs_bucket_name=...)`; forgetting `enable_otel_correlation=True` leaves `trace_id` empty and breaks Ops Console Trace Explorer links.
- **Query `agent_events` with `APPROX_QUANTILES`:** Never query fictional table names or group directly by raw latency JSON fields; parse `SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64)` and aggregate with `APPROX_QUANTILES(..., 100)[OFFSET(95)]`.
- **Remember Billing Export Latencies & Forward-Only Labels:** Cloud Billing labels apply forward-only (never retroactively), take up to 1 day to propagate (tags ~1 hr, CUDs ~1.5 days, multi-region backfill up to 5 days; regional exports do not backfill). Attach `workshop` / `agent` labels at deployment via `agents-cli deploy --update-labels`.
- **Purge Sessions & Memory Bank on Teardown:** Deleting a Reasoning Engine alone can leave `\$0.30/GiB-month` Sessions and Memory Bank storage behind. Run `infra/teardown.py --dry-run` and verify `0` active entries after teardown.
- **R5 Safe Default for Publishing (`l05_1`):** Validate `agents-cli publish gemini` offline/dry-run during automated tests so workshop CI does not mutate shared Gemini Enterprise applications.

## Official Documentation References

- [Register & Manage an ADK Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)
- [Register & Manage an A2A Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-a2a-agent)
- [Agent Registry Automatic Registration](https://docs.cloud.google.com/agent-registry/automatic-registration)
- [Agent Registry Manage Agents](https://docs.cloud.google.com/agent-registry/manage-agents)
- [ADK Observability Traces](https://adk.dev/observability/traces/)
- [ADK Cloud Trace Integration](https://adk.dev/integrations/cloud-trace/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [BigQuery Agent Analytics SDK (GitHub)](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK)
- [Agent Platform Online Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-online)
- [Agent Platform Quality Alerts](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/quality-alerts)
- [Detailed Usage Cost Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/detailed-usage)
- [FOCUS Usage Cost Export Schema (Preview)](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
