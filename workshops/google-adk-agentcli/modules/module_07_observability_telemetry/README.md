# Module 07: Production Observability, Tracing & BigQuery Agent Analytics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Module 07: Production Observability, Tracing & BigQuery Agent Analytics** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Module 07: Production Observability, Tracing & BigQuery Agent Analytics**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 07: Production Observability, Tracing & BigQuery Agent Analytics**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to Module 07 of the **Zero-to-Hero Google ADK & `agents-cli` Workshop**.

In this concluding module, you will learn how to instrument autonomous ADK agents with enterprise-grade observability: **OpenTelemetry Distributed Tracing** (via Google Cloud Trace), **Prompt-Response Payload Logging**, and **BigQuery Agent Analytics**.

---

## 🏗️ Architectural Overview

```mermaid
flowchart TD
    subgraph AgentInvocation ["Agent Request Ingress"]
        UserMsg["User Message / Session Query"]
    end

    subgraph ADKInstrumentation ["ADK OpenTelemetry Pipeline"]
        RootSpan["Span: adk.invocation<br/>(Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736)"]
        LLMSpan["Span: gemini.generate_content<br/>(Model: gemini-2.5-flash, Tokens: 412)"]
        ToolSpan["Span: tool.execution<br/>(Tool: query_system_metrics, Latency: 42ms)"]
        EvalSpan["Span: safety.validation<br/>(Passed: True)"]
    end

    subgraph CloudObservabilityDestinations ["Google Cloud Telemetry Sinks"]
        CloudTrace["Google Cloud Trace<br/>(Waterfall Latency Visualization)"]
        CloudLogging["Google Cloud Logging<br/>(Structured JSON Logs & Audit)"]
        BigQueryAnalytics["BigQuery Agent Analytics<br/>(adk_telemetry.agent_runs)"]
    end

    UserMsg --> RootSpan
    RootSpan --> LLMSpan
    LLMSpan --> ToolSpan
    ToolSpan --> EvalSpan

    RootSpan -.->|"Export Spans"| CloudTrace
    LLMSpan -.->|"Prompt & Response Payloads"| CloudLogging
    ADKInstrumentation -.->|"Streaming Inserts"| BigQueryAnalytics
```

---

## 🔍 OpenTelemetry Distributed Tracing

Every ADK agent run automatically creates hierarchical OpenTelemetry spans when enabled:
- **`adk.invocation`**: Root span tracking the entire agent response lifecycle.
- **`llm.call`**: Tracks latency, prompt tokens, candidate tokens, and model name.
- **`tool.call`**: Tracks tool function name, parameters, execution time, and error status.

Deploy with tracing enabled via `agents-cli`:
```bash
agents-cli deploy cloudrun \
  --project my-gcp-project \
  --enable-cloud-trace \
  --trace-sample-rate 1.0
```

---

## 📊 BigQuery Agent Analytics

Google ADK provides native streaming of run metadata into BigQuery for longitudinal business intelligence and SLA tracking:

```bash
agents-cli deploy agent-runtime \
  --project my-gcp-project \
  --bq-analytics my-gcp-project:adk_telemetry_dataset
```

### Table Schema Highlights (`adk_telemetry.agent_runs`)
- `session_id`: Unique identifier for the conversation session.
- `turn_id`: Sequence counter for multi-turn conversations.
- `model`: Gemini model version used.
- `prompt_tokens` & `response_tokens`: Token counts for cost attribution.
- `latency_ms`: Total latency in milliseconds.
- `tool_calls`: Nested array of tools executed with status and duration.
- `status`: `SUCCESS`, `ERROR`, or `INTERRUPTED`.

---

## 📂 Module Structure

```
modules/module_07_observability_telemetry/
├── README.md             # This architecture & observability guide
├── bigquery_queries.sql  # SQL queries for latency, cost, and tool failure analytics
├── .env                  # Environment configuration template
├── agent.py              # Telemetry-instrumented agent with custom span attributes
└── agent_noweb.py        # Offline runner demonstrating trace hierarchy & BQ analytics payloads
```

---

## 🚀 Hands-On Walkthrough

### 1. Verify Tracing & Telemetry Logic Locally (No Web Required)
Run the offline verification runner:
```bash
uv run python agent_noweb.py
```
This tests:
1. OpenTelemetry in-memory span recording.
2. Custom span attribute injection (`agent.version`, `tenant.id`).
3. BigQuery streaming record formatting.
4. Tool latency and error event simulation.

### 2. Run Analytics Queries in BigQuery
Use the SQL queries provided in `bigquery_queries.sql` in the BigQuery Studio Console to measure:
- **P50 / P95 / P99 Latency percentiles** across agent versions.
- **Token consumption and cost per session**.
- **Most frequently failing tools** to identify upstream API fragility.
