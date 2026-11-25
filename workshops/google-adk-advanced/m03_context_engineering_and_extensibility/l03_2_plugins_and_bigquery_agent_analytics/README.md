# Lesson l03_2: Global Plugins and `BigQueryAgentAnalyticsPlugin`

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** BigQuery, Vertex AI

## Why This Matters

Per-agent callbacks (`before_model_callback`, `after_tool_callback`) work well for a single agent, but duplicating audit counters, global system instructions, context filtering, and BigQuery telemetry across every specialist in a multi-agent TheLook deployment creates configuration drift. Worse, passing plugins on deprecated `Runner(plugins=...)` emits warnings, and registering analytics plugins *after* short-circuiting guardrail plugins causes missing audit rows.

ADK `2.15` centralizes cross-cutting concerns on **`App(plugins=[...])`**. In this lesson, you combine a custom `BasePlugin` (`TheLookAuditPlugin`), Google Cloud's **`BigQueryAgentAnalyticsPlugin`** (streaming 17-column lifecycle rows to `agent_analytics.agent_events`), `GlobalInstructionPlugin`, and `ContextFilterPlugin`—keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` for trace hygiene and proving ADK `2.15`'s new **`ToolCallIntegrityPlugin`** detects HMAC tampering on stored function calls.

## Learning Objectives

1. Subclass `google.adk.plugins.BasePlugin` to observe model calls, token counts, and tool executions across an entire `App`.
2. Configure `BigQueryAgentAnalyticsPlugin` targeting `agent_analytics.agent_events` (`table_id="agent_events"`) registered FIRST in `App(plugins=[...])`, and flush cleanly with `await bq_analytics_plugin.close(close_background_transport=True)`.
3. Compose ADK `2.15` built-in plugins (`GlobalInstructionPlugin`, `ContextFilterPlugin`, and `ToolCallIntegrityPlugin`) while keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
4. Diagnose why plugin ordering matters when an earlier plugin short-circuits `before_tool_callback`.

## 🧠 Intuition First

### App-Wide Middleware Pipeline & Registration Order

- **What it does:** Intercepts every agent, model, tool, and event transition inside `App(plugins=[...])` in deterministic list order before per-agent callbacks fire.
- **Why you care:** One line on `App` guarantees every specialist logs to `agent_events`, obeys global currency formatting rules, bounds sliding context windows, and signs tool calls with HMAC-SHA256.
- **Knob to turn:** Always register `BigQueryAgentAnalyticsPlugin` FIRST so short-circuiting or retrying plugins (`ReflectAndRetryToolPlugin`, guardrails) cannot hide events from your analytics stream.
- **Python intuition:**

```python
# illustrative
def plugin_trace(plugins: list[str], short_circuit_at: str) -> list[str]:
    seen = []
    for p in plugins:
        seen.append(p)
        if p == short_circuit_at:
            break
    return seen

print("BQ first:", plugin_trace(["bq_analytics", "guardrail", "audit"], "guardrail"))
print("BQ last :", plugin_trace(["guardrail", "audit", "bq_analytics"], "guardrail"))
```

- **Worked example:** Key ADK `2.15` built-in plugins in the Stage 3 production stack (see Lecture 03 & Cheatsheet 03 for the complete catalog):

| Built-In Plugin | Primary Role | Recommended Position in `App(plugins=[...])` |
| :--- | :--- | :--- |
| `BigQueryAgentAnalyticsPlugin` | Streams 17-column lifecycle rows to `agent_events` via Storage Write API | **First** (captures all downstream decisions) |
| `ToolCallIntegrityPlugin` | HMAC-SHA256 signs stored function calls against session tampering/replay | Early (before tool execution) |
| `GlobalInstructionPlugin` | Appends org-wide formatting/compliance instructions to all agents | Middle |
| `ContextFilterPlugin` | Bounds prompt context to the most recent `N` invocations | Middle / Late |

- **Go deeper:** Review OpenTelemetry and LLM observability patterns in [`04_observability_with_opentelemetry.ipynb`](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Turn"] --> P1["1. BigQueryAgentAnalyticsPlugin<br/>table_id='agent_events'"]
    P1 --> P2["2. TheLookAuditPlugin<br/>model/tool/token counters"]
    P2 --> P3["3. GlobalInstructionPlugin<br/>+ ContextFilterPlugin"]
    P3 --> A["thelook_instrumented_analyst<br/>get_category_margin_kpi"]
    P1 -.->|"Async Storage Write API"| BQ["BigQuery<br/>agent_analytics.agent_events"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/agent.py
+++ m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/agent.py
@@ -1,45 +1,86 @@
-"""Lesson l03_1: Vertex AI ContextCacheConfig (>4,096 tokens) and EventsCompactionConfig."""
+"""Lesson l03_2: Custom BasePlugin + BigQueryAgentAnalyticsPlugin (`agent_events`) on App."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig
+from google.adk.agents.callback_context import CallbackContext
+from google.adk.apps import App
+from google.adk.models.llm_request import LlmRequest
+from google.adk.models.llm_response import LlmResponse
+from google.adk.plugins import BasePlugin, ContextFilterPlugin, GlobalInstructionPlugin
+from google.adk.plugins.bigquery_agent_analytics_plugin import (
+    BigQueryAgentAnalyticsPlugin,
+    BigQueryLoggerConfig,
+)
+from google.adk.tools import BaseTool, ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+_CATEGORY_MARGINS: dict[str, dict[str, Any]] = {
+    "outerwear & coats": {"category": "Outerwear & Coats", "gross_margin_pct": 46.8, "revenue_usd": 184250.00},
+    "jeans": {"category": "Jeans", "gross_margin_pct": 41.2, "revenue_usd": 128410.50},
+}
 
-THELOOK_GOVERNANCE_HANDBOOK = "\n".join(
-    [
-        f"Policy Rule TL-{idx:03d}: For TheLook e-commerce analytics over "
-        f"`bigquery-public-data.thelook_ecommerce` partition slice {idx}, completed revenue "
-        f"must filter `status = 'Complete'`, cap scan volume via `maximum_bytes_billed`, "
-        f"mask customer email/PII before escalation, and benchmark category gross margin "
-        f"against Outerwear & Coats (target 46.5%) and Jeans (target 41.0%) within 30-day return SLAs."
-        for idx in range(1, 240)
-    ]
+
+class TheLookAuditPlugin(BasePlugin):
+    """App-wide audit plugin counting model calls, tool invocations, and cumulative tokens."""
+
+    def __init__(self, name: str = "thelook_audit_plugin") -> None:
+        super().__init__(name=name)
+        self.model_calls: int = 0
+        self.total_tokens: int = 0
+        self.tool_calls: list[str] = []
+
+    async def before_model_callback(
+        self, *, callback_context: CallbackContext, llm_request: LlmRequest
+    ) -> LlmResponse | None:
+        self.model_calls += 1
+        return None
+
+    async def after_model_callback(
+        self, *, callback_context: CallbackContext, llm_response: LlmResponse
+    ) -> LlmResponse | None:
+        usage = getattr(llm_response, "usage_metadata", None)
+        self.total_tokens += int(getattr(usage, "total_token_count", 0) or 0)
+        return None
+
+    async def after_tool_callback(
+        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext, result: dict[str, Any]
+    ) -> dict[str, Any] | None:
+        self.tool_calls.append(tool.name)
+        return None
+
+
+def get_category_margin_kpi(category: str) -> dict[str, Any]:
+    """Fetch TheLook category gross margin percentage and completed revenue in USD."""
+    return dict(_CATEGORY_MARGINS.get(category.strip().lower(), _CATEGORY_MARGINS["outerwear & coats"]))
+
+
+bq_analytics_plugin = BigQueryAgentAnalyticsPlugin(
+    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
+    dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "").strip() or "agent_analytics",
+    table_id="agent_events",
+    config=BigQueryLoggerConfig(enabled=True, batch_size=1, enable_otel_correlation=True),
 )
+audit_plugin = TheLookAuditPlugin()
 
 root_agent = LlmAgent(
-    name="thelook_handbook_advisor",
+    name="thelook_instrumented_analyst",
     model=MODEL_ID,
-    description="Answers TheLook merchandising governance questions using a cached >4,096-token handbook.",
-    instruction=(
-        "Answer concisely in 2 sentences grounded exclusively in the TheLook Analytics "
-        f"Governance Handbook below:\n\n{THELOOK_GOVERNANCE_HANDBOOK}"
-    ),
+    description="TheLook category margin analyst instrumented with global App plugins.",
+    instruction="Call `get_category_margin_kpi` for the requested category and report margin and USD revenue.",
+    tools=[get_category_margin_kpi],
 )
 
 app = App(
-    name="thelook_context_engineering_app",
+    name="thelook_plugins_app",
     root_agent=root_agent,
-    context_cache_config=ContextCacheConfig(
-        cache_intervals=5,
-        ttl_seconds=600,
-        min_tokens=4_096,
-    ),
-    events_compaction_config=EventsCompactionConfig(
-        compaction_interval=3,
-        overlap_size=1,
-    ),
+    plugins=[
+        bq_analytics_plugin,
+        audit_plugin,
+        GlobalInstructionPlugin(global_instruction="Always include currency (USD) and TheLook category name."),
+        ContextFilterPlugin(num_invocations_to_keep=4),
+    ],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Custom `BasePlugin` Telemetry Counter (`agent.py`):** `TheLookAuditPlugin` overrides `before_model_callback`, `after_model_callback`, and `after_tool_callback` without mutating model inputs or outputs.

```python
from google.adk.plugins import BasePlugin

class TheLookAuditPlugin(BasePlugin):
    def __init__(self, name: str = "thelook_audit_plugin") -> None:
        super().__init__(name=name)
        self.model_calls: int = 0
        self.total_tokens: int = 0
        self.tool_calls: list[str] = []

    async def before_model_callback(
        self, *, callback_context: CallbackContext, llm_request: LlmRequest
    ) -> LlmResponse | None:
        self.model_calls += 1
        return None
```

2. **`BigQueryAgentAnalyticsPlugin` First on `App(plugins=[...])` (`agent.py`):** Lazy initialization (`_started = False`) makes importing `agent.py` credential-free for `AgentLoader`, while targeting canonical `table_id="agent_events"`.

```python
from google.adk.apps import App
from google.adk.plugins import ContextFilterPlugin, GlobalInstructionPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)

bq_analytics_plugin = BigQueryAgentAnalyticsPlugin(
    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id"),
    dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "agent_analytics"),
    table_id="agent_events",
    config=BigQueryLoggerConfig(enabled=True, batch_size=1, enable_otel_correlation=True),
)

app = App(
    name="thelook_plugins_app",
    root_agent=root_agent,
    plugins=[
        bq_analytics_plugin,
        audit_plugin,
        GlobalInstructionPlugin(global_instruction="Always include currency (USD) and TheLook category name."),
        ContextFilterPlugin(num_invocations_to_keep=4),
    ],
)
```

3. **Graceful Flush & Offline Toggle (`demo.py`):** In `--offline` mode, `demo.py` sets `bq_analytics_plugin.config.enabled = False` and records an offline `agent_events` schema row in `FakeBigQueryClient`. In live mode, `finally:` calls `await bq_analytics_plugin.close(close_background_transport=True)` so background Storage Write API threads flush and exit cleanly.

## Run It

```bash
# Live default on Google Cloud (writes real rows to agent_analytics.agent_events)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/demo.py

# Deterministic offline CI mode (zero cloud calls; BigQueryLoggerConfig(enabled=False))
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/demo.py --offline

# Inspect the instrumented app in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) proves two production failure modes live in-process:
1. **Plugin ordering:** Registering `_ShortCircuitToolPlugin` ahead of `_TrailingObserverPlugin` skips the trailing `before_tool_callback` (`hits=0`), proving why `BigQueryAgentAnalyticsPlugin` must sit first in `App(plugins=[...])`.
2. **Stored tool-call tampering:** Modifying a stored `FunctionCall`'s arguments inside session history triggers ADK `2.15`'s `ToolCallIntegrityPlugin` HMAC verification, raising `ToolCallIntegrityError` before any tampered call can execute or replay.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (1 tool call + 1 synthesis turn).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI + negligible BigQuery Storage Write API ingestion into the Terraform-managed `agent_analytics.agent_events` table (with default table expiration).
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `LatencyBudgetPlugin(BasePlugin)` measuring per-tool duration in milliseconds and flagging slow tools inside `App(plugins=[...])`. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/exercise.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_1_context_caching_and_compaction`](../l03_1_context_caching_and_compaction/README.md) (`App`-level context caching and compaction).
- **Next lesson:** [`l03_3_agent_skills_and_skill_registry`](../l03_3_agent_skills_and_skill_registry/README.md) (progressive skill disclosure with `SkillToolset` and Preview `GCPSkillRegistry`).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Architecture 03](../../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md).

## Official Documentation

- [ADK Plugins Overview](https://adk.dev/plugins/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)

## Go Deeper

- [Observability with OpenTelemetry](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
