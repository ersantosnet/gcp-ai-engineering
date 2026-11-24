# Lesson `l03_3`: Agents as Tools (`AgentTool`)

> **Estimated time:** 25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

As an analyst agent accumulates domain responsibilities—SQL metric lookups, executive synthesis, policy comparison, and formatting—packing every prompt rule and tool onto one monolithic `LlmAgent` degrades accuracy and forces you to run expensive flagship models even on narrow SQL lookups. Worse, legacy code often tries to pass nonexistent `name=` or `description=` overrides to `AgentTool(...)` or omits `include_plugins=False`, triggering ADK 2.15 internal nested-runner deprecation warnings.

This lesson decomposes the TheLook analyst into a two-tier hierarchy: a cost-efficient **`thelook_sql_specialist`** running `gemini-3.5-flash-lite` with a typed `CategoryBreakdownRequest` `input_schema`, wrapped inside **`AgentTool(agent=sql_specialist, include_plugins=False)`** and called as a tool by the **`thelook_executive_coordinator`** running `gemini-3.8-flash`.

## Learning Objectives

1. Wrap a focused specialist `LlmAgent` inside `AgentTool(agent=sql_specialist, include_plugins=False)` so execution runs in an isolated nested runner with zero deprecation warnings.
2. Pair `AgentTool` with `input_schema=CategoryBreakdownRequest` so the coordinator receives a strongly typed `category` parameter instead of an untyped `request` string.
3. Apply cost-tiered model routing: `gemini-3.5-flash-lite` (\$0.25/1M input) for the narrow SQL specialist and `gemini-3.8-flash` (\$0.75/1M input) for executive synthesis.
4. Contrast `AgentTool` (isolated nested session; coordinator stays in control) against `sub_agents=[...]` with `mode="single_turn"` (inline sub-agent invocation within the same session).

## 🧠 Intuition First

- **What it does:** `AgentTool` packages an entire `LlmAgent` (its model, instruction, `input_schema`, and tools) behind a standard tool interface. When the coordinator calls `thelook_sql_specialist(category="Outerwear & Coats")`, ADK launches an isolated nested runner, executes the specialist's BigQuery lookup, and hands only the specialist's final text back to the coordinator as a `FunctionResponse`.
- **Why you care:** Keeping SQL boilerplate, raw tool responses, and retries inside an isolated specialist prevents context clutter in the parent coordinator and lets you pick the cheapest Gemini model per sub-task.
- **Knob to turn:** `include_plugins=False` prevents ADK 2.15's internal nested runner from emitting `runners.py:376: DeprecationWarning`; `skip_summarization=True` (optional) lets you return the specialist's text verbatim without a second coordinator LLM turn when no synthesis is needed.
- **Python intuition:**
  ```python
  # illustrative
  # Flash-Lite input is 3x cheaper than Flash ($0.25/1M vs $0.75/1M):
  specialist_cost_ratio = 0.25 / 0.75  # 0.333x per input token
  ```
- **Worked example:** Delegating `2,000` input tokens of SQL schema + query execution to `thelook_sql_specialist` on `gemini-3.5-flash-lite` (\$0.25/1M input, \$1.50/1M output) costs `\$0.0005` in input tokens versus `\$0.0015` on `gemini-3.8-flash`—saving **67%** on specialist input tokens while the coordinator only sees a concise 25-token summary.
- **Go deeper:** Study multi-agent composition patterns in [`learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb), permission boundaries in [`demos/adk-subagent-permissions/README.md`](../../../../demos/adk-subagent-permissions/README.md), and routing economics in [`demos/adk-model-routing/README.md`](../../../../demos/adk-model-routing/README.md).

## Architecture

```mermaid
sequenceDiagram
    participant User as Executive Caller
    participant Coord as Coordinator (gemini-3.8-flash)
    participant ATool as AgentTool (include_plugins=False)
    participant Spec as thelook_sql_specialist (gemini-3.5-flash-lite)
    participant BQ as BigQuery (thelook_ecommerce)

    User->>Coord: Executive briefing on Outerwear & Coats
    Coord->>ATool: thelook_sql_specialist(category="Outerwear & Coats")
    ATool->>Spec: Run isolated nested session
    Spec->>BQ: fetch_category_metrics(category="Outerwear & Coats")
    BQ-->>Spec: 1,420 orders, $184,250.00
    Spec-->>ATool: Concise factual metric summary
    ATool-->>Coord: FunctionResponse (isolated summary only)
    Coord-->>User: Executive recommendation brief
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_tools_on_google_cloud/l03_2_bigquery_toolset/agent.py
+++ m03_tools_on_google_cloud/l03_3_agents_as_tools/agent.py
@@ -1,44 +1,65 @@
-"""TheLook analyst powered by ADK 2.15 BigQueryToolset with read-only and byte guardrails."""
+"""Hierarchical multi-agent composition wrapping a BigQuery TheLook specialist in AgentTool."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.integrations.bigquery import BigQueryToolset
-from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
+from google.adk.tools import AgentTool
+from google.cloud import bigquery
+from pydantic import BaseModel, Field
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
 
-bq_tool_config = BigQueryToolConfig(
-    write_mode=WriteMode.BLOCKED,
-    maximum_bytes_billed=52_428_800,  # 50 MiB (>= 10_485_760 10 MiB minimum)
-    max_query_result_rows=20,
-    application_name="thelook_analyst_basics",
-    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
-    location="US",
-    job_labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_2"},
-)
 
-bigquery_toolset = BigQueryToolset(
-    bigquery_tool_config=bq_tool_config,
-    tool_filter=[
-        "list_table_ids",
-        "get_table_info",
-        "execute_sql",
-        "search_catalog",
-    ],
+class CategoryBreakdownRequest(BaseModel):
+    """Structured request exposed by AgentTool to the coordinator model."""
+
+    category: str = Field(..., min_length=2, description="TheLook product category to inspect.")
+
+
+def fetch_category_metrics(category: str) -> dict[str, Any]:
+    """Query completed order count and revenue for one TheLook product category."""
+    sql = f"""
+        SELECT
+            p.category,
+            COUNT(DISTINCT oi.order_id) AS orders,
+            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
+        FROM `{THELOOK_DATASET}.order_items` AS oi
+        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
+        WHERE oi.status = 'Complete' AND LOWER(p.category) = LOWER(@category)
+        GROUP BY p.category
+    """
+    cfg = bigquery.QueryJobConfig(
+        maximum_bytes_billed=50 * 1024 * 1024,
+        query_parameters=[bigquery.ScalarQueryParameter("category", "STRING", category)],
+    )
+    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
+    rows = [dict(r) for r in client.query(sql, job_config=cfg).result()]
+    return {"category": category, "rows": rows}
+
+
+sql_specialist = LlmAgent(
+    name="thelook_sql_specialist",
+    model=os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"),
+    description="Queries BigQuery TheLook metrics for a single product category.",
+    instruction=(
+        "ROLE:SQL_SPECIALIST. Call `fetch_category_metrics` for the requested category "
+        "and return a concise factual metric summary."
+    ),
+    input_schema=CategoryBreakdownRequest,
+    tools=[fetch_category_metrics],
 )
 
 root_agent = LlmAgent(
-    name="thelook_bigquery_toolset_agent",
+    name="thelook_executive_coordinator",
     model=DEFAULT_MODEL,
-    description="Read-only TheLook analyst using ADK's built-in BigQueryToolset and Knowledge Catalog search.",
+    description="Executive coordinator that delegates BigQuery lookups to thelook_sql_specialist.",
     instruction=(
-        "You are the TheLook e-commerce analyst with read-only BigQueryToolset access. "
-        "Inspect table schemas or catalog entries before writing SELECT queries against "
-        "`bigquery-public-data.thelook_ecommerce`, keep queries concise with LIMIT, and "
-        "never attempt DML or DDL writes."
+        "ROLE:COORDINATOR. When the user asks about a TheLook product category, invoke "
+        "`thelook_sql_specialist` via AgentTool and synthesize an executive recommendation."
     ),
-    tools=[bigquery_toolset],
+    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
 )
```
<!-- adk-lesson-diff:end -->

- Introduces `CategoryBreakdownRequest`, `fetch_category_metrics` (parameterized, 50 MiB byte-capped BigQuery query), and `sql_specialist` running `GEMINI_LITE_MODEL` (`gemini-3.5-flash-lite`).
- Composes `root_agent` (`thelook_executive_coordinator`) with `AgentTool(agent=sql_specialist, include_plugins=False)` so zero ADK 2.15 deprecation warnings occur.
- Corrects legacy misconceptions that `AgentTool` accepts `name=` or `description=` override kwargs and replaces legacy third-party weather calls with TheLook BigQuery metrics.

## Code Walkthrough

### 1. Cost-Tiered Specialist Wrapped in `AgentTool` (`agent.py`)

`AgentTool` inherits its tool name and description directly from `sql_specialist.name` and `sql_specialist.description`, and inherits its JSON Schema parameter (`category`) from `sql_specialist.input_schema`:

```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from pydantic import BaseModel, Field


class CategoryBreakdownRequest(BaseModel):
    category: str = Field(..., min_length=2, description="TheLook product category to inspect.")


sql_specialist = LlmAgent(
    name="thelook_sql_specialist",
    model=os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"),
    description="Queries BigQuery TheLook metrics for a single product category.",
    instruction=(
        "ROLE:SQL_SPECIALIST. Call `fetch_category_metrics` for the requested category "
        "and return a concise factual metric summary."
    ),
    input_schema=CategoryBreakdownRequest,
    tools=[fetch_category_metrics],
)

root_agent = LlmAgent(
    name="thelook_executive_coordinator",
    model=DEFAULT_MODEL,
    description="Executive coordinator that delegates BigQuery lookups to thelook_sql_specialist.",
    instruction=(
        "ROLE:COORDINATOR. When the user asks about a TheLook product category, invoke "
        "`thelook_sql_specialist` via AgentTool and synthesize an executive recommendation."
    ),
    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
)
```

### 2. `AgentTool` vs. `sub_agents` (`mode="single_turn"`)

Use **`AgentTool`** when you want full session isolation (a fresh nested session per call so specialist tool traces do not bloat parent history) and want the parent model to treat the specialist identically to a function call. Use **`sub_agents=[...]`** with `mode="single_turn"` (covered in `google-adk-intermediate`) when the specialist should read and share the caller's live session history directly.

## Run It

```bash
# Live default (Vertex AI coordinator + Flash-Lite BigQuery specialist)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_3_agents_as_tools/demo.py

# Deterministic offline CI mode (drives both coordinator and specialist via turns_by_agent)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_3_agents_as_tools/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) demonstrates two verified ADK 2.15 `AgentTool` invariants:

1. **Passing `name="custom"` to `AgentTool(...)` raises `TypeError`:** `AgentTool.__init__` accepts `(agent, skip_summarization=False, *, include_plugins=True, propagate_grounding_metadata=False)`—there are no `name` or `description` overrides; set `name` and `description` on the wrapped `LlmAgent`.
2. **Inspecting `AgentTool._get_declaration()`:** Confirms `name == 'thelook_sql_specialist'` and `typed_params == ['category']` derived from `CategoryBreakdownRequest`.

## Cost and Cleanup

- **Multi-Tier Vertex AI Pricing (`adk_lab/pricing.json`):** Coordinator uses `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output); specialist uses `gemini-3.5-flash-lite` (\$0.25/1M input, \$1.50/1M output). `RunConfig(max_llm_calls=12)` caps calls; BigQuery scan is capped at `50 MiB`.
- **Cleanup:** Read-only BigQuery query creates no persistent cloud resources. Audit ledger entries via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement `wrap_specialist_as_tool(specialist) -> AgentTool` returning `AgentTool(agent=specialist, include_plugins=False)`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_3_agents_as_tools/exercise.py

# Reference solution verification (verifies outer AgentTool call, inner BigQuery tool execution, and 0 warnings)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_3_agents_as_tools/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l03_2`: First-Party `BigQueryToolset` and Knowledge Catalog Search](../l03_2_bigquery_toolset/README.md)
- **Next Lesson:** [Lesson `l03_4`: Grounding with Google Search and Vertex AI Search](../l03_4_google_search_and_vertex_ai_search/README.md)
- **Module Overview:** [Module 03 — Tools on Google Cloud](../README.md)

## Official Documentation

- [ADK Custom Function Tools (`AgentTool`)](https://adk.dev/tools-custom/function-tools/)
- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [Gemini 3.5 Flash-Lite on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)

## Go Deeper

- [Multi-Agent Patterns (`learning/16`)](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- **See Also:** [ADK Sub-Agent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)
- **See Also:** [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
