# Lecture 05 — Enterprise Publishing, Observability (`agent_events`), Online Eval, FinOps & Ops Console

- **Module Alignment:** `m05_publish_observe_operate` + `console/` (Stage 4 Ops Console on `127.0.0.1:8087`)
- **Lessons Covered:** `l05_1_publish_to_gemini_enterprise_and_registry`, `l05_2_observability_trace_and_bigquery_analytics`, `l05_3_online_evaluation_and_quality_alerts`, `l05_4_finops_and_teardown`, `l05_5_capstone_production_ops_console`
- **Google Cloud Services:** Gemini Enterprise, Agent Registry, Cloud Trace (`--otel_to_cloud`), BigQuery Storage Write API (`agent_events`), Looker Studio, Vertex AI Online Evaluation (`OnlineEvaluatorService`), Cloud Monitoring Alerts, Cloud Billing Detailed & Preview FOCUS Exports, Budgets
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0`
- **Companion Navigation:** [Workshop README](../README.md) | [Lectures Index](./README.md) | [Architecture 05](../architectures/05_publish_observability_online_eval_finops_and_console_topology.md) | [Cheatsheet 04](../cheatsheets/04_observability_agent_events_sql_and_traces.md) | [Cheatsheet 05](../cheatsheets/05_finops_billing_exports_budgets_and_teardown.md) | [Slide Deck 03](../slides/03_publish_observability_finops_and_ops_console_deck.md)

## 1. Engineering Problem & Production Stakes

Shipping a healthy Vertex AI Agent Runtime or Cloud Run container in Module 04 marks the beginning — not the end — of production ownership. Across enterprise AI fleets, four Day-2 operational failures routinely turn a successful launch into an unmaintainable support burden within 30 days.

### Failure Mode 1 — Invisible "Shadow Agents" & Broken Discovery Registration

Teams deploy agents to Cloud Run or Agent Runtime, paste raw endpoint URLs into internal chat channels, and never register them in **Gemini Enterprise** or **Agent Registry**. Security teams lose visibility over which service accounts call BigQuery, business analysts cannot discover approved agents inside Gemini Enterprise, and legacy scripts fail when engineers guess wrong IAM roles (for example, granting non-existent role names instead of `roles/run.invoker`) or stale CLI flags.

### Failure Mode 2 — Uncorrelated Traces, Privacy Leaks & Broken Telemetry SQL

Operators frequently treat Cloud Trace and BigQuery analytics as separate islands — or misconfigure both simultaneously:

1. **Missing `trace_id` joins:** `BigQueryLoggerConfig.enable_otel_correlation` defaults to **`False`** in ADK `2.15.0`. Leaving it untouched populates `agent_events` without Cloud Trace IDs, making it impossible to jump from a p95 latency spike in SQL to the exact distributed span waterfall.
2. **Accidental prompt logging & `TelemetryConfig` confusion:** Engineers mistake `adk telemetry disable` (which toggles ADK CLI usage analytics only!) or `TelemetryConfig` (which sets capture/semconv opt-ins, NOT PII redaction) for privacy protection, while forgetting `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
3. **Broken analytics queries:** Legacy snippets query fictional tables instead of `agent_events` or try to `GROUP BY` raw JSON latency strings instead of aggregating `SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64)` via `APPROX_QUANTILES`.

### Failure Mode 3 — Silent Quality Drift, Naive `100%` Online Grading & Orphaned Storage Spend

Even when offline PR evaluations pass `100%`, production data distributions shift: a new product category enters `thelook_ecommerce`, or upstream tool latency spikes. Grading `100%` of `100,000` monthly turns online burns **`\$600/month`** in AutoRater calls, while skipping online monitoring leaves silent regressions undetected for weeks. Simultaneously, unlabeled deployments break Cloud Billing FinOps attribution (labels apply forward-only!), and deleting Reasoning Engines without purging Sessions and Memory Bank leaves **`\$0.30/GiB-month`** storage charges running indefinitely.

Module 05 closes the entire Day-2 operational loop — culminating in the **Stage 4 Capstone (`l05_5`)** and **Ops Console (`console/` on `127.0.0.1:8087`)**.

## 2. Core Mental Model & First Principles

Day-2 Agent Operations unite **four planes** into a single closed feedback loop centered on `reference_app/`:

1. **Discovery & Governance Plane (Gemini Enterprise + Agent Registry):**
   - `agents-cli publish gemini --gemini-app-id` (`agents-cli==1.15.0`) registers deployed agents into Gemini Enterprise using either `--registration-type adk` (native Agent Runtime `:streamQuery` from `deployment_metadata.json`) or `--registration-type a2a` (`--agent-card-url` pointing to `/.well-known/agent-card.json` on Cloud Run or GKE).
   - **Agent Registry** maintains the canonical fleet catalog via automatic discovery for Agent Runtime plus declarative labels on Cloud Run (`--functional-type=mcp-server`) and GKE (`registry.gke.io/functional-type`).
2. **Dual-Plane Privacy-First Observability (Cloud Trace + BigQuery `agent_events`):**
   - **Cloud Trace (`--otel_to_cloud` + `AutoTracingPlugin`)** answers *"Why was this single turn slow?"* via ADK `2.15.0`'s OpenTelemetry GenAI semantic convention spans: `invocation` -> `invoke_agent <agent.name>` -> `generate_content <model>` / `execute_tool <tool.name>` / `invoke_node <node.name>` (replacing earlier ADK 1.x `agent_run` / `call_llm` span names).
   - **BigQuery `agent_events` (`BigQueryAgentAnalyticsPlugin`)** answers *"What are our fleet-wide p95 latency, failing tools, and prompt cache hit ratio over the last 7 days?"* using the BigQuery Storage Write API with `enable_otel_correlation=True` and GCS offload (`> 500 KB`).
3. **Continuous Online Quality Loop (`OnlineEvaluatorService` -> Cloud Monitoring -> Loss Clusters):**
   - Instead of grading every single turn, `OnlineEvaluatorService` runs on a scheduled ~10-minute loop sampling a stratified slice (such as `5%`) of live Cloud Trace/Logging traffic, scores traces asynchronously, and exports `aiplatform.googleapis.com/online_evaluator/scores` to Cloud Monitoring alert policies. Alert fires feed straight back into Module 02 (`eval analyze` -> golden regression test -> GEPA).
4. **FinOps Attribution & Zero-Orphan Teardown (`pricing.json` + Billing Exports + Ops Console):**
   - Token economics (`Standard` vs. `Flex` on `global`, `90%` context caching, `10:1` vs. `20:1` PT cached-token burndown) combine with BigQuery Cloud Billing Detailed (`gcp_billing_export_resource_v1_*`) and optional Preview FOCUS (`gcp_billing_export_focus_*`) exports — plus local synthetic exports in `data/` when learners lack Billing Admin IAM — surfaced in the loopback **Ops Console (`127.0.0.1:8087`)**.

## 3. Intuition & One Worked Quantitative Example

The central Day-2 economics question is: **how small can our continuous online evaluation sample be while still detecting a genuine quality drop rapidly and affordably?**

### Operational Sampling & Confidence Equations

For $N_{\text{mo}}$ monthly turns graded at AutoRater cost $c_{\text{turn}}$ with sampling fraction $r \in (0, 1]$, sampled turn count is $n = r \cdot N_{\text{mo}}$, monthly grading spend is $\text{Cost}_{\text{online}} = n \cdot c_{\text{turn}}$, and the worst-case (at $p = 0.5$) 95% confidence interval half-width on pass-rate estimation is:

$$E_{95} = 1.96 \cdot \sqrt{\frac{0.25}{n}} = \frac{0.98}{\sqrt{r \cdot N_{\text{mo}}}}$$

### Concise Python Verification (`pricing.json` Grounded)

```python
import math
n_mo, c_turn, r = 100_000, 0.006, 0.05
spend_100 = n_mo * c_turn
n_sample = n_mo * r
spend_5 = n_sample * c_turn
ci_95_pct = 1.96 * math.sqrt(0.25 / n_sample) * 100
print(f"100%: \${spend_100:.0f}/mo | 5%: \${spend_5:.0f}/mo ({(1-r)*100:.1f}% saved, +/-{ci_95_pct:.1f}% CI)")
```

### Worked Numerical Calculation (`100,000` Monthly Turns — Online Eval, `agent_events` & Flex/Cache FinOps)

1. **Online Evaluation Stratified Sampling (`100,000` turns/month, 2 AutoRaters at `\$0.006 / turn` combined):**
   - **Naive `100%` grading (`100,000` turns):** `100,000 × \$0.006 = \$600.00 / month`.
   - **`5%` stratified sampling (`5,000` turns/month across 10-minute `OnlineEvaluatorService` windows):** `5,000 × \$0.006 = \$30.00 / month` — **`95.0%` monthly cost savings** (`\$570/month` saved) while bounding worst-case 95% confidence half-width to **`±1.39%` (`±1.4%`)**! Even a 5-point drift in `MULTI_TURN_TASK_SUCCESS` stands out well beyond statistical noise.
2. **BigQuery `agent_events` Telemetry Footprint (`100,000` turns × `~6` events/turn = `600,000` rows/month):**
   - At `~2 KB` average compressed JSON/metadata per row (with payloads `> 500 KB` offloaded to GCS via `gcs_bucket_name`), monthly ingestion occupies `~1.2 GiB`, costing **`~\$1.25 / month`** in Storage Write API + partitioned active storage.
3. **Gemini Token FinOps Optimization (`gemini-3.8-flash` @ `\$0.75/\$3.75` per 1M):**
   - Standard PayGo uncached (`3,500` in / `400` out × `100,000` turns): `\$262.50` input + `\$150.00` output = **`\$412.50 / month`**.
   - Enabling `90%` context caching on `2,800` static schema/instruction tokens (`\$0.075/1M`) plus `50%`-discounted **Flex PayGo on `global`** for eligible asynchronous analytical jobs cuts monthly token spend by over `70%` (`~\$108.40 / month`).

![Module 05 Online Evaluation Sampling Economics and Stage 4 FinOps Attribution](../assets/05_observability_agent_events_p95_and_finops_attribution.png)

For deeper first-principles foundations of OpenTelemetry instrumentation and LLM serving economics, see [`learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb`](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb), [`learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb`](../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb), [`demos/vertex-consumption-options/README.md`](../../../demos/vertex-consumption-options/README.md), and [`demos/adk-context-caching/README.md`](../../../demos/adk-context-caching/README.md).

## 4. ADK `2.15.0` & Agents CLI `1.15.0` Internals

Every command, span name, plugin parameter, and billing table schema below was verified directly against `google-agents-cli==1.15.0`, `google-adk==2.15.0`, and `workshops/google-adk-shared/adk_lab/pricing.json`.

### 4.1 `agents-cli==1.15.0` `publish gemini` & Agent Registry Surface (`l05_1`)

In `agents-cli==1.15.0`, the publish command group exposes **`agents-cli publish gemini`** as the primary documented command and **`--gemini-app-id`** (env `GEMINI_APP_ID`) as the primary app identifier flag. Existing scripts calling `agents-cli publish gemini-enterprise` or `--gemini-enterprise-app-id` continue working seamlessly because both are retained as hidden (`hidden=True`) backwards-compatible aliases in `cmd_publish_group.py` and `cmd_publish.py`.

| Flag (`agents-cli publish gemini`) | Purpose & Mode Requirement |
| :--- | :--- |
| `--gemini-app-id TEXT` (`GEMINI_APP_ID`) | Primary Gemini Enterprise application ID (hidden legacy alias: `--gemini-enterprise-app-id`) |
| `--registration-type [adk\|a2a]` | Selects ADK native registration (`:streamQuery`) vs. A2A federation (`/.well-known/agent-card.json`) |
| `--agent-runtime-id TEXT` / `--metadata-file` | Reasoning Engine ID (auto-read from `deployment_metadata.json` for ADK mode) |
| `--agent-card-url TEXT` | Public/internal A2A Agent Card URL for Cloud Run or GKE A2A mode (requires `roles/run.invoker`) |
| `--deployment-target [agent_runtime\|cloud_run\|gke]` | Target runtime metadata for Gemini Enterprise invocation routing |
| `--display-name`, `--description`, `--tool-description` | Human- and orchestrator-facing discovery metadata inside Gemini Enterprise |
| `--authorization-id`, `--project-id`, `--project-number`, `--list`, `-i` | OAuth/IAM authorization resource, project context, and fleet listing |

### 4.2 ADK `2.15.0` OpenTelemetry GenAI Spans, `TelemetryConfig`, `adk telemetry` & `AutoTracingPlugin`

Enable Cloud Trace export with `--otel_to_cloud` on `adk deploy {agent_engine,cloud_run,gke}`, `adk web`, `adk api_server`, or `get_fast_api_app(..., otel_to_cloud=True)` (and hyphenated `--otel-to-cloud` on `agents-cli playground`/`run`).

- **ADK `2.15.0` OTel GenAI Span Hierarchy** (replacing earlier ADK 1.x `agent_run` and `call_llm` names):
  - `invocation` -> `invoke_agent <agent.name>` -> `generate_content <model>` / `execute_tool <tool.name>` / `invoke_node <node.name>`.
- **Content-Capture Privacy Controls (`google/adk/telemetry/context.py`):**
  - `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`: defaults `'true'` on legacy ADK spans -> **MUST set `false`** in `.env.example` (logs `"{}"`).
  - `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`: defaults `NO_CONTENT` (`NO_CONTENT`, `EVENT_ONLY`, `SPAN_ONLY`, `SPAN_AND_EVENT`).
  - GCS multimodal upload: `OTEL_INSTRUMENTATION_GENAI_UPLOAD_FORMAT=jsonl`, `OTEL_INSTRUMENTATION_GENAI_COMPLETION_HOOK=upload`, `OTEL_INSTRUMENTATION_GENAI_UPLOAD_BASE_PATH=gs://...`.
  - `ADK_TELEMETRY_IGNORE_RUN_CONFIG=true`: locks runtime telemetry strictly to process environment variables.
- **`TelemetryConfig` vs. `adk telemetry`:**
  - `from google.adk.telemetry import TelemetryConfig` (`frozen=True, extra='forbid'`): fields `genai_semconv_stability_opt_in`, `capture_message_content`, `adk_experimental_telemetry_opt_in`, `experimental_features_opt_in`, attached via `RunConfig(telemetry=TelemetryConfig(...))`. **Controls capture & semconv opt-in ONLY — NOT PII redaction.**
  - `adk telemetry status|enable|disable`: toggles **ADK CLI usage metrics only** — completely unrelated to OpenTelemetry agent tracing!
- **`AutoTracingPlugin`:** `from google.adk.plugins import AutoTracingPlugin` (`*, name='AutoTracingPlugin', extra_scope_prefixes=(), tracer=None, max_repr_len=4096, max_recorded_yields=16, max_walk_depth=30`).

```python
from google.adk.agents.run_config import RunConfig
from google.adk.telemetry import TelemetryConfig

safe_run_config = RunConfig(
    max_llm_calls=12,
    telemetry=TelemetryConfig(
        genai_semconv_stability_opt_in="experimental",
        capture_message_content="NO_CONTENT",
    ),
)
```

### 4.3 `BigQueryAgentAnalyticsPlugin` & 17-Column `agent_events` Contract

`BigQueryAgentAnalyticsPlugin` streams events asynchronously via BigQuery Storage Write API + PyArrow into `agent_events` (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`):

- **`BigQueryLoggerConfig` Defaults to Override:** `table_id="agent_events"` (default), `create_views=True` (default), **`enable_otel_correlation=False`** (**set `True`!**), and **`gcs_bucket_name=None`** (**set to workshop bucket to offload `> 500 KB` payloads**).
- **Read-Only Consumer Ecosystem (`BigQuery-Agent-Analytics-SDK`):** Provides verified SQL templates, a `37`-chart Looker Studio dashboard template, Looker Block, and Streamlit/Grafana integrations.

| Column Group | Exact `agent_events` Columns (17 Total) | Primary Analytical Use |
| :--- | :--- | :--- |
| **Event Core** | `timestamp`, `event_id`, `event_type`, `agent` | Partition pruning (`DATE(timestamp)`), deduplication (`ROW_NUMBER()`), per-agent cohort filters |
| **Session & Trace Keys** | `session_id`, `invocation_id`, `user_id`, `trace_id`, `span_id`, `parent_span_id` | Multi-turn session stitching and Cloud Trace deep links (`enable_otel_correlation=True`) |
| **Payloads & Usage** | `content` (`JSON`), `content_parts` (`ARRAY<STRUCT<...>>`), `attributes` (`JSON`) | Token counts (`prompt_token_count`, `cached_content_token_count`), tool names, GCS offload refs |
| **Latency & Status** | `latency_ms` (`JSON`: `$.total_ms`, `$.time_to_first_token_ms`), `status`, `error_message`, `is_truncated` | `APPROX_QUANTILES` p50/p95 latency, TTFT SLO tracking, tool error triage |

### 4.4 Cloud Billing Exports (Detailed & Preview FOCUS), PT Burndown & Quotas

| Meter / Table | Verified Specification (`2026-11-24`) | Operational Detail |
| :--- | :--- | :--- |
| **Detailed Billing Export** | `gcp_billing_export_resource_v1_<ID>` | Resource-level attribution via `LEFT JOIN UNNEST(labels)` |
| **FOCUS Billing Export (Preview)** | `gcp_billing_immutable_<ID>_<Loc>.gcp_billing_export_focus_<ID>` | Normalized FinOps `EffectiveCost`/`BilledCost` + `LEFT JOIN UNNEST(x_Labels)`; **2-year free storage TTL** |
| **Export Latency & Labels** | First load hours; labels `<= 1d` (forward-only!); tags `~1h`; CUDs `~1.5d`; multi-region backfill `<= 5d` (no regional backfill) | Tag deployments early via `agents-cli deploy --update-labels`; use `data/synthetic_billing_export_*` offline |
| **PT Cached Burndown** | `10:1` (`0.10`) on Gemini 3.x (`gemini-3.8-flash`, `gemini-3.5-flash-lite`); `20:1` (`0.05`) on `gemini-4-argon` | Cached input tokens burn `10x`–`20x` slower against Provisioned Throughput commitments |
| **Agent Platform Quotas** | Standard: `90` query/min, `100` session writes/min, `1,000` sandbox exec/min; Express: `10` resources, `10` QPM, `10` writes/min | Serialize deploy smoke tests and set `--qps` caps on evaluation loops |

## 5. Google Cloud Reference Architecture & Dataflow

The diagrams below map how deployed `reference_app/` feeds Gemini Enterprise, Agent Registry, Cloud Trace, BigQuery `agent_events`, `OnlineEvaluatorService`, Cloud Billing exports, and the loopback **Ops Console (`127.0.0.1:8087`)**.

```mermaid
flowchart TD
    APP["Deployed reference_app/<br/>Agent Runtime / Cloud Run / GKE"]

    subgraph DISCOVERY["Discovery & Publishing (l05_1)"]
        GE["Gemini Enterprise<br/>agents-cli publish gemini --gemini-app-id<br/>(--registration-type adk | a2a)"]
        REG["Agent Registry<br/>Auto-Registration & Fleet URNs"]
    end

    subgraph TELEM["Dual-Plane Observability (l05_2)"]
        TR["Cloud Trace (--otel_to_cloud + AutoTracingPlugin)<br/>invocation -> invoke_agent -> generate_content / execute_tool"]
        BQ["BigQueryAgentAnalyticsPlugin (Storage Write API)<br/>17-col agent_events (enable_otel_correlation=True)"]
        OFF["GCS Offload (>500 KB payloads)"]
    end

    subgraph MONITOR["Continuous Quality & FinOps (l05_3 - l05_4)"]
        ONL["OnlineEvaluatorService (10-min, 5% sample)<br/>aiplatform.googleapis.com/online_evaluator/scores"]
        ALT["Cloud Monitoring Quality Alerts<br/>& Looker Studio (37-Chart Template)"]
        BILL["Cloud Billing Export<br/>Detailed resource_v1 & Preview FOCUS (or data/ synthetic)"]
    end

    OPS["Stage 4 Ops Console (console/, l05_5)<br/>get_fast_api_app on 127.0.0.1:8087<br/>Status | Eval Scores | Trace Deep Links | Cost per Agent"]

    APP --> GE
    APP --> REG
    APP --> TR
    APP --> BQ --> OFF
    TR --> ONL --> ALT
    TR --> OPS
    BQ --> ALT
    BQ --> OPS
    BILL --> OPS
    REG --> OPS
```

```mermaid
sequenceDiagram
    participant User as Enterprise Analyst (Gemini Enterprise)
    participant App as Deployed reference_app/
    participant Trace as Cloud Trace (OTel GenAI)
    participant BQ as BigQuery (agent_events)
    participant Online as OnlineEvaluatorService (10-min)
    participant Ops as Ops Console (127.0.0.1:8087)

    User->>App: Ask TheLook Q4 return-rate question
    App->>Trace: Emit invocation -> invoke_agent -> generate_content & execute_tool
    App->>BQ: Stream correlated event rows (trace_id, span_id, latency_ms)
    App-->>User: Grounded answer
    Online->>Trace: Sample 5% of completed turns asynchronously
    Online->>Online: Grade MULTI_TURN_TASK_SUCCESS & TOOL_USE_QUALITY
    Online-->>Ops: Export online_evaluator/scores metric & fire alert if < 0.85
    Ops->>BQ: Query APPROX_QUANTILES p95 latency & Detailed/FOCUS cost by label
    Ops-->>Ops: Render inline status, trace deep link & cost breakdown (zero popups)
```

## 6. Annotated Production Walkthrough

Module 05 executes across five lessons (`l05_1`–`l05_5`) plus the loopback **Ops Console (`console/`)**.

### 6.1 Lesson `l05_1` — Publishing to Gemini Enterprise (`1.15.0`) & Agent Registry

```bash
# ADK registration reading deployment_metadata.json (validated offline/dry-run per R5!)
agents-cli publish gemini \
  --gemini-app-id "$GEMINI_APP_ID" \
  --registration-type adk \
  --display-name "TheLook Executive KPI Analyst" \
  --description "Read-only e-commerce revenue and return-rate analyst over BigQuery"

# A2A registration for a Cloud Run or GKE deployment (ensure roles/run.invoker is granted)
agents-cli publish gemini \
  --gemini-app-id "$GEMINI_APP_ID" \
  --registration-type a2a \
  --agent-card-url "https://thelook-analyst-us-central1.run.app/.well-known/agent-card.json" \
  --deployment-target cloud_run

# Note: agents-cli publish gemini-enterprise --gemini-enterprise-app-id remains a hidden alias

# Agent Registry auto-registration labels (Cloud Run vs. GKE metadata)
gcloud run services update thelook-mcp-server --region us-central1 \
  --update-labels functional-type=mcp-server
```

On GKE Autopilot workloads, adding the annotation `registry.gke.io/functional-type: "MCP_SERVER"` (or `"AGENT"`) to the Kubernetes Service manifest enables automatic Agent Registry fleet discovery without manual console registration.

### 6.2 Lesson `l05_2` — Correlated `AutoTracingPlugin`, `BigQueryAgentAnalyticsPlugin` & `agent_events` SQL

Attach both plugins to the ADK `2.15.0` `App` with trace correlation enabled:

```python
import os
from google.adk.apps import App
from google.adk.plugins import AutoTracingPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)

bq_analytics = BigQueryAgentAnalyticsPlugin(
    project_id=os.environ["GOOGLE_CLOUD_PROJECT"],
    dataset_id="agent_analytics",
    table_id="agent_events",
    config=BigQueryLoggerConfig(
        create_views=True,
        enable_otel_correlation=True,
        gcs_bucket_name=os.getenv("ADK_ANALYTICS_OFFLOAD_BUCKET"),
    ),
)

app = App(
    name="thelook_analyst",
    root_agent=root_agent,
    plugins=[AutoTracingPlugin(), bq_analytics],
)
```

Query p95 latency and error rates cleanly over `agent_events`:

```sql
SELECT
  agent,
  COUNT(*) AS turns,
  ROUND(APPROX_QUANTILES(SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)], 1) AS p95_ms,
  ROUND(100.0 * COUNTIF(status = 'ERROR') / COUNT(*), 2) AS error_rate_pct
FROM `agent_analytics.agent_events`
WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  AND event_type = 'LLM_RESPONSE'
GROUP BY agent
ORDER BY p95_ms DESC;
```

### 6.3 Lessons `l05_3`–`l05_5` — Online Eval Alerts, FinOps Exports & Ops Console (`:8087`)

Configure a Cloud Monitoring alert policy over `OnlineEvaluatorService`'s `aiplatform.googleapis.com/online_evaluator/scores` metric so any sustained drop in `MULTI_TURN_TASK_SUCCESS` pages operators automatically:

```yaml
displayName: "TheLook Stage 4 — Online Eval Task Success Drop (< 0.85)"
combiner: OR
conditions:
  - displayName: "MULTI_TURN_TASK_SUCCESS below 0.85 for 30m"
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

Attribute net monthly spend per agent label across Detailed Usage (`gcp_billing_export_resource_v1_*`) or Preview FOCUS (`gcp_billing_export_focus_*`):

```sql
-- Detailed Usage Cost Export attribution
SELECT
  COALESCE(lbl.value, 'unlabeled') AS agent_label,
  service.description AS gcp_service,
  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 4) AS net_cost_usd
FROM `billing_export.gcp_billing_export_resource_v1_<BILLING_ACCOUNT_ID>`
LEFT JOIN UNNEST(labels) AS lbl ON lbl.key = 'workshop'
WHERE usage_start_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY agent_label, gcp_service
ORDER BY net_cost_usd DESC;

-- Optional Preview FOCUS normalized attribution (2-year free immutable dataset TTL)
SELECT
  COALESCE(xl.value, 'unlabeled') AS agent_label,
  ServiceName,
  ROUND(SUM(EffectiveCost), 4) AS effective_cost_usd
FROM `gcp_billing_immutable_<ID>_US.gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`
LEFT JOIN UNNEST(x_Labels) AS xl ON xl.key = 'workshop'
WHERE BillingPeriodStart >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)
GROUP BY agent_label, ServiceName
ORDER BY effective_cost_usd DESC;
```

#### Stage 4 Ops Console (`console/` on `127.0.0.1:8087`) Surface

| Console Panel | Live Data Source | Offline / Synthetic Fallback | Safety & Accessibility Rule |
| :--- | :--- | :--- | :--- |
| **Deployment Status** | `deployment_metadata.json` + Agent Runtime / Cloud Run status | Deterministic manifest fixture | Loopback `127.0.0.1:8087` via `get_fast_api_app` |
| **Latest Eval Scores** | `artifacts/grade_results/*.json` + Online Eval metrics | Seeded offline eval baseline | Highlights `--fail-under` drops with `role="alert"` |
| **Cloud Trace Links** | Direct Trace Explorer URLs built from `agent_events.trace_id` | Local fixture trace links | Zero native `alert()`/`confirm()`/`prompt()` dialogs |
| **Cost per Agent** | BigQuery Detailed / Preview FOCUS billing tables | `data/synthetic_billing_export_{detailed.json,focus.csv}` | Separates token, runtime compute, and storage spend |

Launch the Stage 4 Ops Console locally on loopback (`127.0.0.1:8087`), verify `tests/test_console.py`, grade Capstone `l05_5`, and sign off zero-orphan teardown:

```bash
# Run Stage 4 Capstone grader (100/100 on solution.py offline)
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py --offline --target solution.py

# Launch Ops Console bound strictly to loopback (VS Code auto-forwards :8087)
uv run --directory workshops/google-adk-agentcli uvicorn console.app:app --host 127.0.0.1 --port 8087

# Verify Ops Console TestClient suite (zero native browser dialogs, loopback host)
workshops/google-adk-agentcli/.venv/bin/pytest workshops/google-adk-agentcli/tests/test_console.py -q

# Confirm 10-category teardown leaves 0 active entries (including $0.30/GiB-mo storage purge)
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Symptom / Error Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- |
| `agent_events` rows have `NULL` `trace_id` and Ops Console Trace links fail | `BigQueryLoggerConfig.enable_otel_correlation` defaults to `False` in ADK `2.15.0` | Set `enable_otel_correlation=True` explicitly on `BigQueryLoggerConfig` |
| Cloud Monitoring alert never fires despite failing responses | `OnlineEvaluatorService` metric filter targets wrong path or lacks `600s` alignment | Filter `metric.type="aiplatform.googleapis.com/online_evaluator/scores"` with `alignmentPeriod: "600s"` |
| `agents-cli publish gemini` returns permission error calling Cloud Run A2A card | Missing or misnamed IAM role on the Gemini Enterprise caller | Grant `roles/run.invoker` (never fabricated role strings) and verify `--agent-card-url` |
| BigQuery SQL fails with `Table not found` or `Cannot GROUP BY JSON` | Query references fictional table names or groups by raw `latency_ms` JSON | Query `agent_analytics.agent_events` and parse `SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64)` inside `APPROX_QUANTILES` |
| Prompts remain visible in Cloud Trace despite running `adk telemetry disable` | `adk telemetry` controls CLI usage metrics only, while legacy ADK span capture defaults ON | Set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` |
| Billing query returns zero rows for newly added agent labels | Cloud Billing labels are forward-only (never retroactive) and take up to `1` day to propagate | Apply labels before launch via `agents-cli deploy --update-labels` and test offline with `data/synthetic_billing_export_*` |
| Monthly bill still shows `\$0.30/GiB-mo` after deleting Reasoning Engine | Engine deletion did not purge persisted Sessions and Memory Bank storage | Always tear down through `infra/teardown.py` (`adk_lab.teardown`), which purges all 10 categories |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Day-2 Decision Axis | Recommended Stage 4 Pattern | Simpler Alternative | Trade-Off Analysis |
| :--- | :--- | :--- | :--- |
| **Observability architecture** | Cloud Trace (`--otel_to_cloud`) + BigQuery `agent_events` (`enable_otel_correlation=True`) | Cloud Logging print statements only | Correlated trace + BigQuery unlocks both waterfall debugging and fleet-wide SQL p95 / Looker Studio reporting (`~\$1.25/mo`). |
| **Online evaluation rate** | `5%` stratified sampling (`\$30/mo`, `±1.4%` CI) | `100%` grading (`\$600/mo`) or `0%` (blind) | `5%` preserves tight 10-minute drift detection while cutting AutoRater spend by `95.0%`. |
| **Billing export format** | Detailed `resource_v1` + optional Preview FOCUS (`x_Labels`, 2-yr free TTL) | Standard export (`gcp_billing_export_v1_*`) | Standard lacks `resource.name`; Detailed + FOCUS support per-agent chargeback and multi-cloud FinOps normalization. |
| **Ops Console UX** | Loopback `127.0.0.1:8087` FastAPI app + inline `role="status"`/`role="alert"` banners | Ad-hoc scripts or native `alert()` popups | Loopback is safe on Cloudtop; inline banners stay accessible and automatically verified by `tests/test_console.py`. |

### Mandatory Security, Privacy & Teardown Guardrails for Module 05

- **Never Confuse `TelemetryConfig` with PII Redaction:** `TelemetryConfig` only selects capture mode and OTel semconv flags. Pair `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` with Cloud DLP (`after_tool_callback`, repository DLP-first rule) and regional Model Armor templates for real PII defense.
- **Keep `l05_1` Publishing Offline/Dry-Run in Automated Smoke (R5):** Validate `agents-cli publish gemini` flags and metadata parsing without mutating shared Gemini Enterprise applications.
- **90-Day Pricing Staleness Guard:** `adk_lab.usage` warns whenever `adk_lab/pricing.json` entries exceed 90 days old — refresh verified rates before forecasting annual budgets.
- **Zero-Orphan Sign-Off:** Run `python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run` at the end of every live session and confirm `0` remaining active ledger entries across all 10 resource categories.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Question 1 — Sizing an Online Evaluation Sample for `±2.0%` Confidence
Your fleet grows to `250,000` monthly turns (`2` AutoRaters at `\$0.006/turn`). What is the monthly cost and worst-case 95% confidence interval half-width at `2%` sampling (`5,000` turns) vs. `100%` grading?

<details>
<summary>Worked Solution</summary>

- **`100%` grading:** `250,000 × \$0.006 = \$1,500.00 / month`.
- **`2%` stratified sampling (`n = 5,000` turns):** `5,000 × \$0.006 = \$30.00 / month` (`98.0%` cost savings!).
- **Worst-case 95% CI half-width:** `1.96 × sqrt(0.25 / 5,000) = 0.01386` -> **`±1.4%`** (well inside the `±2.0%` target because binomial confidence width depends on absolute sample size `n`, not population percentage!).

</details>

### Question 2 — Tracing ADK `2.15.0` Spans & Correlating `agent_events`
An operator inspects Cloud Trace for a slow TheLook request on ADK `2.15.0`, and then opens BigQuery `agent_events` to find other slow turns from the same agent. What exact ADK `2.15.0` OTel GenAI span names will they see, and what `BigQueryLoggerConfig` parameter is mandatory to link `agent_events` rows back to Cloud Trace?

<details>
<summary>Worked Solution</summary>

ADK `2.15.0` emits OpenTelemetry GenAI semantic convention spans: `invocation` -> `invoke_agent <agent.name>` -> `generate_content <model>` / `execute_tool <tool.name>` / `invoke_node <node.name>` (replacing ADK 1.x `agent_run` and `call_llm` names). To populate `trace_id` and `span_id` inside `agent_events`, you MUST set **`enable_otel_correlation=True`** on `BigQueryLoggerConfig` (because its default is `False`).

</details>

### Question 3 — `agents-cli==1.15.0` Publishing Flags & Legacy Alias Compatibility
An existing release script runs `agents-cli publish gemini-enterprise --gemini-enterprise-app-id "$APP_ID" --registration-type a2a --agent-card-url "$CARD_URL"`. Does this still run on `agents-cli==1.15.0`, and what is the canonical `1.15.0` form you should teach new teams?

<details>
<summary>Worked Solution</summary>

Yes, existing scripts keep working because `publish gemini-enterprise` and `--gemini-enterprise-app-id` remain hidden backwards-compatible aliases in `agents-cli==1.15.0`. For all new documentation and pipelines, teach the primary `1.15.0` syntax:
`agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --registration-type a2a --agent-card-url "$CARD_URL"`.

</details>

### Question 4 — Preventing Post-Teardown Phantom Charges
Two weeks after tearing down a workshop Reasoning Engine directly in the Google Cloud Console, your billing export still reports small ongoing Agent Platform storage charges. Why did that happen, and how does `infra/teardown.py` prevent it?

<details>
<summary>Worked Solution</summary>

While idle Agent Runtime compute bills `\$0.00`, persisted **Sessions and Memory Bank storage** continue billing **`\$0.30/GiB-month`** until explicitly purged. Running `uv run --directory workshops/google-adk-agentcli python infra/teardown.py` invokes `adk_lab.teardown` across all 10 resource categories — deleting Reasoning Engines AND explicitly purging Sessions, Memory Bank records, context caches, Pub/Sub/Eventarc resources, and ephemeral BigQuery/GCS/Firestore artifacts.

</details>

### Official Documentation & Companion Links

- [Register & Manage an ADK Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)
- [Register & Manage an A2A Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-a2a-agent)
- [Agent Registry Automatic Registration](https://docs.cloud.google.com/agent-registry/automatic-registration)
- [Agent Registry Manage Agents](https://docs.cloud.google.com/agent-registry/manage-agents)
- [ADK Observability Overview](https://adk.dev/observability/)
- [ADK Observability Traces](https://adk.dev/observability/traces/)
- [ADK Observability Logging](https://adk.dev/observability/logging/)
- [ADK Observability Metrics](https://adk.dev/observability/metrics/)
- [ADK Cloud Trace Integration](https://adk.dev/integrations/cloud-trace/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [BigQuery Agent Analytics SDK (GitHub)](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK)
- [Agent Platform Observability Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/overview)
- [Agent Platform Trace Explorer](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/traces)
- [Agent Platform Online Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-online)
- [Agent Platform Quality Alerts](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/quality-alerts)
- [Agent Platform Pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing)
- [Agent Platform Quotas & Limits](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-quotas)
- [Cloud Billing Budgets & Alerts](https://docs.cloud.google.com/billing/docs/how-to/budgets)
- [Export Cloud Billing Data to BigQuery](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery)
- [Detailed Usage Cost Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/detailed-usage)
- [FOCUS Usage Cost Export Schema (Preview)](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export)
- **Go Deeper:** [`learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb`](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) · [`learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb`](../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) · [`demos/vertex-consumption-options/README.md`](../../../demos/vertex-consumption-options/README.md) · [`demos/adk-context-caching/README.md`](../../../demos/adk-context-caching/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
