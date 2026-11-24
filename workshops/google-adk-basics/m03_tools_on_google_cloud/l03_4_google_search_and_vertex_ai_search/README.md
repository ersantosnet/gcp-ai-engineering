# Lesson `l03_4`: Grounding with Google Search and Vertex AI Search

> **Estimated time:** 25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.05 (live) | **Google Cloud services:** Vertex AI, Google Search Grounding, Vertex AI Search | **Preview note:** Vertex AI Search MCP interface (`discoveryengine.googleapis.com/mcp`) is Preview

## Why This Matters

An analyst comparing TheLook's `8.4%` outerwear return rate against industry peers needs two completely different knowledge planes: fresh **public web benchmarks** (`google_search`) and **private internal company policies** (`VertexAiSearchTool`) indexed from [`data/thelook_policies/`](../../data/thelook_policies/thelook_return_policy.md). Attaching both built-in grounding tools—or mixing built-in grounding with custom function tools—directly onto one `LlmAgent` violates Gemini's single-grounding-tool restriction unless properly isolated.

This lesson solves that cleanly using the `AgentTool` pattern from `l03_3`: one dedicated `thelook_web_researcher` holds `google_search`, a second dedicated `thelook_policy_researcher` holds `VertexAiSearchTool`, and `root_agent` orchestrates both via `AgentTool(agent=..., include_plugins=False)`.

## Learning Objectives

1. Contrast public web grounding (`google_search`) with private enterprise corpus grounding (`VertexAiSearchTool`) over the synthetic TheLook policy documents under `data/thelook_policies/`.
2. Construct canonical Discovery Engine data store resource paths (`projects/<project>/locations/<location>/collections/default_collection/dataStores/<id>`).
3. Respect Gemini's built-in grounding single-tool constraint by isolating each grounding tool on its own specialist wrapped in `AgentTool(..., include_plugins=False)` (and know when `bypass_multi_tools_limit=True` applies).
4. Understand the optional Terraform datastore toggle (`enable_vertex_ai_search = true`) and Preview Vertex AI Search MCP surface (`discoveryengine.googleapis.com/mcp`).

## 🧠 Intuition First

- **What it does:** `google_search` grounds Gemini replies in live public web results with citations, while `VertexAiSearchTool` grounds replies in your private indexed enterprise documents (such as TheLook's return policy, SLA, KPI glossary, and governance rules).
- **Why you care:** Separating public vs. private grounding specialists prevents policy hallucinations (the model cites your actual 30-day return window and \$500 supervisor threshold) and lets a single coordinator synthesize external market context alongside internal compliance rules.
- **Knob to turn:** `max_results=5` on `VertexAiSearchTool` bounds retrieved snippets per query; `THELOOK_SEARCH_LOCATION` and `VERTEX_AI_SEARCH_DATA_STORE_ID` (falling back to `THELOOK_SEARCH_DATA_STORE_ID`) parameterize the Discovery Engine path without hardcoding real project numbers.
- **Python intuition:**
  ```python
  # illustrative
  datastore_path = (
      f"projects/{project_id}/locations/{location}"
      f"/collections/default_collection/dataStores/{data_store_id}"
  )
  ```
- **Worked example:** When asked to compare public apparel benchmarks against TheLook's internal return policy, `thelook_grounding_coordinator` issues parallel `AgentTool` calls to `thelook_web_researcher` (reporting `15–20%` industry apparel return rates) and `thelook_policy_researcher` (citing the 30-day unworn return window and \$500 supervisor-approval threshold from `thelook_return_policy.md`), then synthesizes both answers clearly.
- **Go deeper:** Review tool grounding patterns in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and [`demos/adk-tools-showcase/README.md`](../../../../demos/adk-tools-showcase/README.md).

## Architecture

```mermaid
flowchart LR
    Coord["LlmAgent: thelook_grounding_coordinator"] --> AT1["AgentTool (include_plugins=False)<br/>thelook_web_researcher"]
    Coord --> AT2["AgentTool (include_plugins=False)<br/>thelook_policy_researcher"]
    AT1 --> Web["google_search<br/>(Public Web Benchmarks)"]
    AT2 --> VAS["VertexAiSearchTool<br/>(dataStores/thelook-policies-ds)"]
    VAS --> Docs["TheLook Policy Corpus<br/>(data/thelook_policies/*.md)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_tools_on_google_cloud/l03_3_agents_as_tools/agent.py
+++ m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/agent.py
@@ -1,65 +1,58 @@
-"""Hierarchical multi-agent composition wrapping a BigQuery TheLook specialist in AgentTool."""
+"""Comparing public Google Search grounding and enterprise Vertex AI Search grounding."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import AgentTool
-from google.cloud import bigquery
-from pydantic import BaseModel, Field
+from google.adk.tools import AgentTool, VertexAiSearchTool, google_search
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
+PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
+SEARCH_LOCATION = os.getenv("THELOOK_SEARCH_LOCATION", "global")
+DATA_STORE_NAME = (
+    os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID")
+    or os.getenv("THELOOK_SEARCH_DATA_STORE_ID")
+    or "thelook-policies-ds"
+)
+DATA_STORE_PATH = (
+    f"projects/{PROJECT_ID}/locations/{SEARCH_LOCATION}"
+    f"/collections/default_collection/dataStores/{DATA_STORE_NAME}"
+)
 
+web_search_agent = LlmAgent(
+    name="thelook_web_researcher",
+    model=DEFAULT_MODEL,
+    description="Grounds answers in live public web results using Google Search.",
+    instruction=(
+        "ROLE:WEB_SEARCH. Use Google Search to gather concise public e-commerce "
+        "return-rate benchmarks and cite sources."
+    ),
+    tools=[google_search],
+)
 
-class CategoryBreakdownRequest(BaseModel):
-    """Structured request exposed by AgentTool to the coordinator model."""
-
-    category: str = Field(..., min_length=2, description="TheLook product category to inspect.")
-
-
-def fetch_category_metrics(category: str) -> dict[str, Any]:
-    """Query completed order count and revenue for one TheLook product category."""
-    sql = f"""
-        SELECT
-            p.category,
-            COUNT(DISTINCT oi.order_id) AS orders,
-            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
-        FROM `{THELOOK_DATASET}.order_items` AS oi
-        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
-        WHERE oi.status = 'Complete' AND LOWER(p.category) = LOWER(@category)
-        GROUP BY p.category
-    """
-    cfg = bigquery.QueryJobConfig(
-        maximum_bytes_billed=50 * 1024 * 1024,
-        query_parameters=[bigquery.ScalarQueryParameter("category", "STRING", category)],
-    )
-    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
-    rows = [dict(r) for r in client.query(sql, job_config=cfg).result()]
-    return {"category": category, "rows": rows}
-
-
-sql_specialist = LlmAgent(
-    name="thelook_sql_specialist",
-    model=os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"),
-    description="Queries BigQuery TheLook metrics for a single product category.",
+policy_search_agent = LlmAgent(
+    name="thelook_policy_researcher",
+    model=DEFAULT_MODEL,
+    description="Grounds answers in internal TheLook policy documents via Vertex AI Search.",
     instruction=(
-        "ROLE:SQL_SPECIALIST. Call `fetch_category_metrics` for the requested category "
-        "and return a concise factual metric summary."
+        "ROLE:POLICY_SEARCH. Use Vertex AI Search over the TheLook policy data store "
+        "to cite exact return-window, supervisor-approval, and SLA rules."
     ),
-    input_schema=CategoryBreakdownRequest,
-    tools=[fetch_category_metrics],
+    tools=[VertexAiSearchTool(data_store_id=DATA_STORE_PATH, max_results=5)],
 )
 
 root_agent = LlmAgent(
-    name="thelook_executive_coordinator",
+    name="thelook_grounding_coordinator",
     model=DEFAULT_MODEL,
-    description="Executive coordinator that delegates BigQuery lookups to thelook_sql_specialist.",
+    description="Compares public web benchmarks with internal TheLook policies.",
     instruction=(
-        "ROLE:COORDINATOR. When the user asks about a TheLook product category, invoke "
-        "`thelook_sql_specialist` via AgentTool and synthesize an executive recommendation."
+        "ROLE:GROUNDING_COORDINATOR. Call `thelook_web_researcher` for public apparel "
+        "benchmarks and `thelook_policy_researcher` for internal TheLook rules, then "
+        "compare both sources clearly."
     ),
-    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
+    tools=[
+        AgentTool(agent=web_search_agent, include_plugins=False),
+        AgentTool(agent=policy_search_agent, include_plugins=False),
+    ],
 )
```
<!-- adk-lesson-diff:end -->

- Introduces two grounded specialist agents (`web_search_agent` with `google_search` and `policy_search_agent` with `VertexAiSearchTool`) isolated behind `AgentTool(..., include_plugins=False)`.
- Parameterizes the Discovery Engine resource path via `GOOGLE_CLOUD_PROJECT`, `THELOOK_SEARCH_LOCATION`, and `VERTEX_AI_SEARCH_DATA_STORE_ID` (with `THELOOK_SEARCH_DATA_STORE_ID` fallback) with zero hardcoded project numbers.
- Grounds internal policy answers on the synthetic four-document corpus in [`data/thelook_policies/`](../../data/thelook_policies/thelook_return_policy.md).

## Code Walkthrough

### 1. Isolated Public & Enterprise Grounding Specialists (`agent.py`)

Each grounding tool lives on its own dedicated `LlmAgent`, and `root_agent` composes them via `AgentTool(..., include_plugins=False)`:

```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool, VertexAiSearchTool, google_search

web_search_agent = LlmAgent(
    name="thelook_web_researcher",
    model=DEFAULT_MODEL,
    description="Grounds answers in live public web results using Google Search.",
    instruction=(
        "ROLE:WEB_SEARCH. Use Google Search to gather concise public e-commerce "
        "return-rate benchmarks and cite sources."
    ),
    tools=[google_search],
)

policy_search_agent = LlmAgent(
    name="thelook_policy_researcher",
    model=DEFAULT_MODEL,
    description="Grounds answers in internal TheLook policy documents via Vertex AI Search.",
    instruction=(
        "ROLE:POLICY_SEARCH. Use Vertex AI Search over the TheLook policy data store "
        "to cite exact return-window, supervisor-approval, and SLA rules."
    ),
    tools=[VertexAiSearchTool(data_store_id=DATA_STORE_PATH, max_results=5)],
)
```

In `--offline` mode, `adk_lab.offline.patch_agent_models()` traverses both `AgentTool` inner agents automatically and strips remote grounding tools so `ScriptedLlm` replays `offline_script.json` cleanly with zero cloud calls.

## Run It

> [!NOTE]
> Live Vertex AI Search execution requires `discoveryengine.googleapis.com` and an indexed data store (enable optional `enable_vertex_ai_search = true` in `infra/terraform.tfvars` and upload `data/thelook_policies/*.md`). Because provisioning a Discovery Engine datastore is optional, `l03_4` runs offline by default in CI and is optional for live runs.

```bash
# Deterministic offline CI mode (drives coordinator + both grounding specialists, zero cloud calls)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/demo.py --offline

# Live mode (requires Vertex AI + provisioned Vertex AI Search datastore `VERTEX_AI_SEARCH_DATA_STORE_ID`)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/demo.py

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) checks two real grounding traps:

1. **Calling `VertexAiSearchTool()` without `data_store_id` or `search_engine_id`:** Raises `ValueError` immediately at construction time.
2. **Mixing built-in grounding tools with custom tools on a single agent:** Gemini enforces a built-in grounding single-tool limit; isolating each grounding tool via `AgentTool(..., include_plugins=False)` (or setting `bypass_multi_tools_limit=True` when supported) prevents runtime HTTP `400` errors.

## Cost and Cleanup

- **LLM & Grounding Guardrails:** `RunConfig(max_llm_calls=12)` caps calls across coordinator + specialists (`gemini-3.8-flash` at \$0.75/1M input, \$3.75/1M output; Google Search grounding carries per-request grounding fees when live, \$0.00 offline).
- **Cleanup:** If you opted into `enable_vertex_ai_search = true` in `infra/`, destroy it when finished via `terraform -chdir=workshops/google-adk-basics/infra destroy` and verify zero active entries with `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `build_datastore_resource_path(project_id, location, data_store_id) -> str`: construct the canonical Discovery Engine path.
2. `build_policy_search_tool(data_store_path, max_results=5) -> VertexAiSearchTool`: validate the path format and `1 <= max_results <= 20`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l03_3`: Agents as Tools (`AgentTool`)](../l03_3_agents_as_tools/README.md)
- **Next Lesson:** [Lesson `l03_5`: Exact Quantitative Analysis with `BuiltInCodeExecutor`](../l03_5_code_execution/README.md)
- **Module Overview:** [Module 03 — Tools on Google Cloud](../README.md)

## Official Documentation

- [ADK Grounding Overview](https://adk.dev/grounding/)
- [ADK Google Search Grounding](https://adk.dev/grounding/google_search_grounding/)
- [ADK Google Search Integration](https://adk.dev/integrations/google-search/)
- [ADK Vertex AI Search / Agent Search Integration](https://adk.dev/integrations/agent-search/)
- [Grounding with Google Search on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-google-search)
- [Grounding with Vertex AI Search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-vertex-ai-search)

## Go Deeper

- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
