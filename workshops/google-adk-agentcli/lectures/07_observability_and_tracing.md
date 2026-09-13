# Lecture 07: Enterprise Observability, Cloud Trace & BigQuery Analytics

In Lecture 07, we explore **Phase 7 (Observe)**: monitoring, debugging, and auditing deployed agents in production using Google Cloud's enterprise telemetry stack.

---

## 1. The Three Observability Tiers

To balance debugging needs, audit compliance, and cost, `agents-cli` structures observability into three distinct tiers:

| Tier | Primary Capability | Default State | Best For |
|---|---|---|---|
| **Tier 1: Cloud Trace** | Distributed tracing via OpenTelemetry spans | Enabled by default | Diagnosing latency bottlenecks and error call stacks |
| **Tier 2: Prompt-Response Logging** | Raw LLM inputs, outputs, and tool calls exported to GCS | Enabled on deploy | Regulatory auditing and security DLP reviews |
| **Tier 3: BigQuery Agent Analytics** | Structured tabular event streaming into BigQuery | Opt-in (`--bq-analytics`) | Looker dashboards, billing metrics, offline evals |

---

## 2. Tier 1: Cloud Trace (OpenTelemetry)

Every invocation of an ADK agent produces structured OpenTelemetry spans organized hierarchically:

```text
[Trace] invocation
  └── [Span] agent_run (per agent in multi-agent workflows)
        ├── [Span] call_llm (model latency, token count, prompt hash)
        └── [Span] execute_tool (tool execution time, input args, return code)
```

In the Google Cloud Console under **Cloud Trace**, developers can inspect waterfall timelines to identify whether latency is driven by LLM inference, database queries, or network timeouts.

---

## 3. Tier 3: BigQuery Agent Analytics Plugin

When scaffolded with `--bq-analytics`, the project includes the BigQuery Agent Analytics plugin. Every conversational turn streams structured events into a BigQuery dataset:

### Sample Analytic Queries:

#### 1. Average Latency by Tool Call:
```sql
SELECT
  tool_name,
  COUNT(1) as total_invocations,
  ROUND(AVG(duration_ms), 2) as avg_latency_ms,
  ROUND(MAX(duration_ms), 2) as max_latency_ms
FROM `my_project.agent_analytics.tool_executions`
GROUP BY tool_name
ORDER BY avg_latency_ms DESC;
```

#### 2. Token Burn & Cost per User Session:
```sql
SELECT
  session_id,
  SUM(prompt_tokens) as total_prompt_tokens,
  SUM(completion_tokens) as total_output_tokens,
  ROUND(SUM(estimated_cost_usd), 4) as session_cost_usd
FROM `my_project.agent_analytics.llm_calls`
GROUP BY session_id
ORDER BY session_cost_usd DESC
LIMIT 20;
```

With BigQuery Agent Analytics, engineering teams can build custom Looker Studio dashboards to monitor user adoption, track ROI, and detect anomalous agent behavior in real time.
