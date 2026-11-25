# Lesson l04_1: Agent Lifecycle Callbacks and Structured Cloud Logging

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, Cloud Logging

## Why This Matters

When an enterprise analytics agent serving TheLook e-commerce stakeholders runs in production, relying on `print()` statements or asking the model to "log its own timing" fails immediately during an incident. You need deterministic, JSON-structured audit entries in Google Cloud Logging (`agent_start`, `agent_end`, `duration_sec`, `invocation_id`) that record every invocation—and an instant kill switch (`maintenance_mode`) that halts execution *before* spending Vertex AI tokens during warehouse maintenance windows.

## Learning Objectives

1. Attach `before_agent_callback` and `after_agent_callback` to an `LlmAgent` to instrument every invocation boundary deterministically.
2. Emit structured JSON payloads to Google Cloud Logging (`google.cloud.logging.Client().logger(...).log_struct(...)`) while keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
3. Short-circuit an agent turn with zero LLM calls by returning a `google.genai.types.Content` object from `before_agent_callback`.
4. Persist per-turn telemetry (`turn_start_time`, `last_run_duration_sec`, `lifecycle_log_count`) in `callback_context.state` without altering prompt instructions.

## 🧠 Intuition First

### Lifecycle Interceptors as Middleware

- **What it does:** `before_agent_callback` runs immediately before an agent starts reasoning; `after_agent_callback` runs immediately after the agent finishes. Returning `None` lets execution continue; returning a `types.Content` object from `before_agent_callback` skips the model call altogether.
- **Why you care:** Operational controls—maintenance kill switches, SLA latency budgets, and compliance audit logs—must execute deterministically in Python rather than depending on prompt compliance.
- **Knob to turn:** Flip `state["maintenance_mode"] = True` (or an external feature flag) to halt model traffic instantly without redeploying the agent container.
- **Python intuition:**

```python
# illustrative
elapsed = round(time.time() - state["turn_start_time"], 4)
decision = "short_circuit" if state.get("maintenance_mode") else "proceed"
```

- **Worked example:** Under a 2,000-query/day TheLook analyst workload on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output), a 15-minute maintenance window with 80 blocked requests avoids 80 wasted LLM calls and keeps P99 error latency below 5 ms:

| Execution Path | Callback Return Value | LLM Calls | Structured Log Event | Typical Latency |
| :--- | :--- | :-: | :--- | :-: |
| Normal analyst turn | `before_agent_callback -> None` | 1 | `agent_start` + `agent_end` | 450–900 ms |
| Maintenance short-circuit | `before_agent_callback -> types.Content` | 0 | `agent_short_circuited` | `< 5 ms` |

- **Go deeper:** Review [Observability with OpenTelemetry](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) for end-to-end trace and log correlation patterns.

## Architecture

```mermaid
flowchart LR
    U["User Prompt"] --> BA["on_before_agent<br/>Record turn_start_time"]
    BA -->|"maintenance_mode = True"| SC["Return types.Content<br/>0 LLM Calls"]
    BA -->|"maintenance_mode = False"| LLM["thelook_lifecycle_agent<br/>Gemini 3.8 Flash"]
    SC --> LOG["Cloud Logging<br/>adk_thelook_lifecycle"]
    LLM --> AA["on_after_agent<br/>Compute duration_sec"]
    AA --> LOG
    AA --> OUT["Final Executive Response"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/agent.py
+++ m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/agent.py
@@ -1,91 +1,95 @@
-"""Lesson l03_3: Hybrid orchestration with Workflow as NodeTool and AgentTool(include_plugins=False)."""
+"""Lesson l04_1: Structured Cloud Logging lifecycle callbacks and maintenance short-circuit."""
 
 from __future__ import annotations
 
 import os
+import time
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import AgentTool
-from google.adk.workflow import Workflow
-from pydantic import BaseModel, Field
+from google.adk.agents.callback_context import CallbackContext
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
 
 
-class KpiWorkflowInput(BaseModel):
-    """Typed input schema automatically exposed on the wrapped NodeTool."""
-
-    category: str = Field(description="TheLook product category to evaluate.")
+def configure_clients(*, log_sink: Any = None) -> None:
+    """Inject an optional structured log sink (used by demos and unit tests)."""
+    if log_sink is None:
+        _CLIENTS.pop("log_sink", None)
+    else:
+        _CLIENTS["log_sink"] = log_sink
 
 
-def configure_clients(*, bq_client: Any = None) -> None:
-    """Inject or reset optional BigQuery client for deterministic testing."""
-    if bq_client is None:
-        _CLIENTS.pop("bq", None)
-    else:
-        _CLIENTS["bq"] = bq_client
+def _emit_log(payload: dict[str, Any]) -> None:
+    """Write a structured audit record to the injected sink or Google Cloud Logging."""
+    sink = _CLIENTS.get("log_sink")
+    if sink is not None:
+        sink(payload)
+        return
+    from google.cloud import logging as cloud_logging
+
+    client = cloud_logging.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+    logger = client.logger("adk_thelook_lifecycle")
+    logger.log_struct(payload, severity=str(payload.get("severity", "INFO")))
 
 
-def extract_category_row(node_input: KpiWorkflowInput) -> dict[str, Any]:
-    """Extract read-only BigQuery KPI metrics for the requested TheLook category."""
-    sql = (
-        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
-        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
-        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
-        "WHERE oi.status = 'Complete' AND p.category = @category GROUP BY p.category LIMIT 1"
+def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
+    """Record turn start timestamp, enforce maintenance short-circuit, and emit audit log."""
+    callback_context.state["turn_start_time"] = time.time()
+    if callback_context.state.get("maintenance_mode"):
+        _emit_log(
+            {
+                "event": "agent_short_circuited",
+                "severity": "WARNING",
+                "agent": callback_context.agent_name,
+                "invocation_id": callback_context.invocation_id,
+            }
+        )
+        return types.Content(
+            role="model",
+            parts=[types.Part.from_text(text="TheLook analytics agent is in maintenance mode.")],
+        )
+    _emit_log(
+        {
+            "event": "agent_start",
+            "severity": "INFO",
+            "agent": callback_context.agent_name,
+            "invocation_id": callback_context.invocation_id,
+        }
     )
-    client = _CLIENTS.get("bq")
-    if client is not None:
-        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
-    else:
-        from google.cloud import bigquery
-
-        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        cfg = bigquery.QueryJobConfig(
-            maximum_bytes_billed=MAX_BYTES_BILLED,
-            query_parameters=[
-                bigquery.ScalarQueryParameter("category", "STRING", node_input.category)
-            ],
-        )
-        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
-    top = next((r for r in rows if r.get("category") == node_input.category), rows[0] if rows else {})
-    return {
-        "category": node_input.category,
-        "orders": int(top.get("orders", 0)),
-        "revenue_usd": float(top.get("revenue_usd", 0.0)),
-    }
+    return None
 
 
-workflow_brief_writer = LlmAgent(
-    name="workflow_brief_writer",
-    model=MODEL_ID,
-    instruction="ROLE:WF_WRITER Summarize the extracted TheLook category metrics in one executive sentence.",
-)
+def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
+    """Compute per-turn duration, update session counters, and emit completion log."""
+    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
+    duration_sec = round(max(0.0, time.time() - start_ts), 4)
+    callback_context.state["last_run_duration_sec"] = duration_sec
+    callback_context.state["lifecycle_log_count"] = (
+        int(callback_context.state.get("lifecycle_log_count", 0)) + 1
+    )
+    _emit_log(
+        {
+            "event": "agent_end",
+            "severity": "INFO",
+            "agent": callback_context.agent_name,
+            "invocation_id": callback_context.invocation_id,
+            "duration_sec": duration_sec,
+        }
+    )
+    return None
 
-kpi_workflow = Workflow(
-    name="thelook_kpi_workflow",
-    description="Deterministic 2-step BigQuery KPI extract and executive summary workflow.",
-    input_schema=KpiWorkflowInput,
-    edges=[("START", extract_category_row, workflow_brief_writer)],
-)
-
-glossary_agent = LlmAgent(
-    name="kpi_glossary_specialist",
-    model=MODEL_ID,
-    description="Defines TheLook e-commerce KPI formulas such as return rate, AOV, and gross margin.",
-    instruction="ROLE:GLOSSARY Define the requested TheLook e-commerce KPI formula concisely.",
-)
 
 root_agent = LlmAgent(
-    name="thelook_hybrid_orchestrator",
+    name="thelook_lifecycle_agent",
     model=MODEL_ID,
-    description="Calls deterministic KPI workflows as NodeTool and delegates glossary lookups via AgentTool.",
+    description="TheLook e-commerce KPI analyst with Cloud Logging lifecycle callbacks.",
     instruction=(
-        "ROLE:HYBRID_ORCH Call thelook_kpi_workflow for deterministic KPI extraction and "
-        "kpi_glossary_specialist for formula definitions, then combine both in a clear answer."
+        "ROLE:LIFECYCLE_ANALYST You are a TheLook e-commerce KPI analyst. "
+        "Give a concise 2-sentence executive answer."
     ),
-    tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)],
+    before_agent_callback=on_before_agent,
+    after_agent_callback=on_after_agent,
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

The core agent in `agent.py` stays strictly declarative (`<= 60` logical lines, zero `try/except`, zero offline branches). It lazily constructs `google.cloud.logging.Client()` on live runs and accepts an injected `log_sink` via `configure_clients(...)` for offline testing:

```python
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.genai import types
```

`on_before_agent` timestamps the turn and checks `callback_context.state.get("maintenance_mode")`:

```python
def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
    """Record turn start timestamp, enforce maintenance short-circuit, and emit audit log."""
    callback_context.state["turn_start_time"] = time.time()
    if callback_context.state.get("maintenance_mode"):
        _emit_log(
            {
                "event": "agent_short_circuited",
                "severity": "WARNING",
                "agent": callback_context.agent_name,
                "invocation_id": callback_context.invocation_id,
            }
        )
        return types.Content(
            role="model",
            parts=[types.Part.from_text(text="TheLook analytics agent is in maintenance mode.")],
        )
    _emit_log(
        {
            "event": "agent_start",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
        }
    )
    return None
```

`on_after_agent` records `last_run_duration_sec` and increments `lifecycle_log_count` in session state before emitting `agent_end`:

```python
def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
    """Compute per-turn duration, update session counters, and emit completion log."""
    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
    duration_sec = round(max(0.0, time.time() - start_ts), 4)
    callback_context.state["last_run_duration_sec"] = duration_sec
    callback_context.state["lifecycle_log_count"] = (
        int(callback_context.state.get("lifecycle_log_count", 0)) + 1
    )
    _emit_log(
        {
            "event": "agent_end",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
            "duration_sec": duration_sec,
        }
    )
    return None
```

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) creates an isolated session with `state={"maintenance_mode": True}` and sends an urgent analytics prompt. `on_before_agent` intercepts the request, logs `"event": "agent_short_circuited"` with severity `"WARNING"`, and returns `types.Content(...)` immediately. Because the model is never invoked, `RunConfig(max_llm_calls=1)` consumes zero tokens while operators receive an explicit status message.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` by default and prints token and USD estimates via `adk_lab.usage`.
- **Cloud Logging footprint:** Each live run writes two lightweight JSON entries (`< 1 KB`) to `adk_thelook_lifecycle`; free-tier Cloud Logging allotment (50 GiB/month) easily covers workshop usage.
- **Privacy default:** `cfg.apply_warning_free_env()` sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and structured logs record metadata (`event`, `agent`, `invocation_id`, `duration_sec`) rather than raw user prompts.
- **Zero-orphan teardown:** Confirm zero active workshop ledger entries at any time with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_audit_callbacks(sink)` so that:

1. `before_cb` writes `turn_start_time` into `callback_context.state` and short-circuits with a `types.Content` message when `state["read_only_lock"]` is truthy.
2. `after_cb` computes `last_run_duration_sec`, stores it in state, and emits an `agent_end` record to `sink`.
3. Verify your work against the reference solution:

```bash
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_3_workflows_as_tools_and_decision_matrix`](../../m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/README.md)
- **Next lesson:** [`l04_2_tool_guardrails`](../l04_2_tool_guardrails/README.md)
- **Companion hubs:** [Lecture 04](../../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Architecture 04](../../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [ADK Logging and Observability](https://adk.dev/observability/logging/)
- [ADK Context Reference](https://adk.dev/context/)

## Go Deeper

- [Observability with OpenTelemetry](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb)
- [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb)
- [ADK Sub-Agent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
