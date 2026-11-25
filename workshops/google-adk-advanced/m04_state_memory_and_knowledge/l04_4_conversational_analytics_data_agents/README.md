# Lesson l04_4: Read-Only Conversational Analytics with `DataAgentToolset`

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live query against provisioned Data Agent) | **Google Cloud services:** Vertex AI, BigQuery, Conversational Analytics Data Agents

## Why This Matters

Giving an LLM raw BigQuery tables means every prompt must rediscover join keys, metric definitions, and business filters (`status NOT IN ('Cancelled', 'Returned')`). Google Cloud Conversational Analytics **Data Agents** encapsulate curated table schemas, glossary terms, and verified SQL rules on the server side, while ADK `2.15.0`'s `DataAgentToolset` exposes them to your agent with a strict read-only switch (`enable_data_agent_modification=False`) and row caps (`max_query_result_rows=50`).

## Learning Objectives

1. Wire `DataAgentToolset` with `DataAgentToolConfig(max_query_result_rows=50, enable_data_agent_modification=False, location=...)` cleanly inside `agent.py` with zero import-time network calls.
2. Contrast raw BigQuery SQL tools (`BigQueryToolset`) against semantic Conversational Analytics Data Agents for governed business-user KPIs.
3. Prove programmatically in Stage 5 Break-It that `enable_data_agent_modification=False` strips mutating management tools (`create_data_agent`, `update_data_agent`, `delete_data_agent`) and exposes strictly 3 read-only tools.
4. Enforce billing-project discipline (`GOOGLE_CLOUD_PROJECT`, never `bigquery-public-data`) and bounded result rows.

## 🧠 Intuition First

### Semantic Layer vs. Raw SQL Generation

- **What it does:** `DataAgentToolset` connects ADK to BigQuery Conversational Analytics Data Agents. When `enable_data_agent_modification=False`, ADK exposes only `list_accessible_data_agents`, `get_data_agent_info`, and `ask_data_agent`.
- **Why you care:** Centralizing KPI formulas inside a Data Agent prevents two analysts from getting conflicting "net revenue" numbers while keeping the runtime agent strictly read-only.
- **Knob to turn:** Pin `enable_data_agent_modification=False` and cap `max_query_result_rows=50` so runaway analytical queries never flood the LLM context window.
- **Python intuition:**

```python
# illustrative
readonly_data_agent_config = DataAgentToolConfig(
    max_query_result_rows=50,
    enable_data_agent_modification=False,
    location="us-central1",
)
toolset = DataAgentToolset(data_agent_tool_config=readonly_data_agent_config)
```

- **Worked example:** Comparing `DataAgentToolset` tool surfaces under read-only vs. admin settings:

| `enable_data_agent_modification` | Exposed ADK Tools | Intended Persona |
| :---: | :--- | :--- |
| `False` (default in `l04_4`) | `list_accessible_data_agents`, `get_data_agent_info`, `ask_data_agent` | Analyst & consumer agents |
| `True` | Above 3 + `create_data_agent`, `update_data_agent`, `delete_data_agent` | Platform admin automation only |

- **Go deeper:** Review [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) to see how ADK toolsets dynamically filter tool declarations before every model turn.

## Architecture

```mermaid
flowchart LR
    Analyst["Business User Question"] --> Agent["thelook_conversational_analyst<br/>(LlmAgent)"]
    Agent -->|"DataAgentToolset<br/>(enable_data_agent_modification=False)"| CA["Conversational Analytics<br/>Data Agent (us-central1)"]
    CA -->|"Governed Semantic SQL<br/>(<= 50 rows)"| BQ["BigQuery TheLook Tables<br/>(Billed to GOOGLE_CLOUD_PROJECT)"]
    BQ --> CA --> Agent --> Analyst
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/agent.py
+++ m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l04_3: Enterprise policy grounding via Vertex AI RAG Engine (`VertexAiRagRetrieval`)."""
+"""Lesson l04_4: Read-only Conversational Analytics over TheLook via ADK `DataAgentToolset`."""
 
 from __future__ import annotations
@@ -6,29 +6,30 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.retrieval.vertex_ai_rag_retrieval import VertexAiRagRetrieval
+from google.adk.tools.data_agent import DataAgentToolset
+from google.adk.tools.data_agent.config import DataAgentToolConfig
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-RAG_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
-RAG_CORPUS = (
-    os.getenv("VERTEX_RAG_CORPUS", "").strip()
-    or f"projects/my-project-id/locations/{RAG_REGION}/ragCorpora/thelook-policies"
+DATA_AGENT_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+
+readonly_data_agent_config = DataAgentToolConfig(
+    max_query_result_rows=50,
+    enable_data_agent_modification=False,
+    location=DATA_AGENT_REGION,
 )
 
-thelook_rag_tool = VertexAiRagRetrieval(
-    name="retrieve_thelook_policies",
-    description="Retrieve grounded policy passages from the TheLook enterprise RAG corpus.",
-    rag_resources=[{"rag_corpus": RAG_CORPUS}],
-    similarity_top_k=3,
-    vector_distance_threshold=0.5,
+thelook_data_agent_toolset = DataAgentToolset(
+    data_agent_tool_config=readonly_data_agent_config,
 )
 
 root_agent = LlmAgent(
-    name="thelook_policy_rag_agent",
+    name="thelook_conversational_analyst",
     model=MODEL_ID,
-    description="TheLook policy advisor grounding return, pricing, and governance answers in Vertex AI RAG Engine.",
+    description="TheLook read-only Conversational Analytics agent backed by BigQuery Data Agents.",
     instruction=(
-        "ROLE:THELOOK_POLICY_RAG_AGENT Answer TheLook return, discount, and data governance questions "
-        "strictly using passages retrieved from the policy corpus. Cite policy IDs and exact thresholds."
+        "ROLE:THELOOK_DATA_AGENT_ANALYST Answer business questions about TheLook revenue, categories, "
+        "and orders using your read-only DataAgentToolset tools (list_accessible_data_agents, "
+        "get_data_agent_info, ask_data_agent). Always target the configured GOOGLE_CLOUD_PROJECT as "
+        "billing projectId rather than bigquery-public-data."
     ),
-    tools=[thelook_rag_tool],
+    tools=[thelook_data_agent_toolset],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays concise (`<= 40` logical lines) and initializes `DataAgentToolset` lazily so `AgentLoader` and `adk web` import cleanly with zero credentials:

```python
from google.adk.agents import LlmAgent
from google.adk.tools.data_agent import DataAgentToolset
from google.adk.tools.data_agent.config import DataAgentToolConfig

readonly_data_agent_config = DataAgentToolConfig(
    max_query_result_rows=50,
    enable_data_agent_modification=False,
    location=DATA_AGENT_REGION,
)
thelook_data_agent_toolset = DataAgentToolset(
    data_agent_tool_config=readonly_data_agent_config,
)
```

In `demo.py`, `--offline` mode swaps `DataAgentToolset` for an offline `ask_data_agent` wrapper backed by `adk_lab.fakes.FakeBigQueryClient`, while Stage 5 Break-It inspects the real ADK `DataAgentToolset.get_tools()` output directly.

Key production guardrails built into `l04_4`:

1. **Read-only tool filtering:** Setting `enable_data_agent_modification=False` excludes `create_data_agent`, `update_data_agent`, and `delete_data_agent` before the model ever sees tool declarations.
2. **Bounded output cardinality:** `max_query_result_rows=50` prevents wide exploratory tables from saturating the LLM prompt budget or inflating token bills.
3. **Regional endpoint separation:** `DATA_AGENT_REGION` reads `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (`us-central1`) rather than `GOOGLE_CLOUD_LOCATION=global`, keeping Conversational Analytics requests routed to a regional endpoint while Gemini 3.x models execute on `global`.
4. **Explicit billing project:** The system instruction directs queries to bill against `GOOGLE_CLOUD_PROJECT` rather than `bigquery-public-data`.

## Run It

### Deterministic Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/demo.py --offline
```

### Live Google Cloud Mode (Requires Pre-Created BigQuery Data Agent)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) instantiates a real ADK `DataAgentToolset` with `enable_data_agent_modification=False`, awaits `toolset.get_tools()`, and asserts that `create_data_agent`, `update_data_agent`, and `delete_data_agent` are absent while only the 3 read-only tools remain.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (backed by `FakeBigQueryClient` + `ScriptedLlm`).
- **Live cost:** BigQuery bytes scanned under your `GOOGLE_CLOUD_PROJECT` (capped by semantic views and `max_query_result_rows=50`) plus nominal Gemini Flash tokens (`< \$0.02`).
- **Cleanup:** This lesson provisions no ephemeral cloud resources when querying an existing Data Agent; `demo.py` Stage 6 exits cleanly with 0 active ledger entries.

## Exercise

Open `exercise.py` and implement `build_readonly_data_agent_config(location, max_rows=50)` enforcing non-global regional location, `enable_data_agent_modification=False`, and `1 <= max_rows <= 500`.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l04_3 — Vertex AI RAG Engine Grounding](../l04_3_rag_engine_grounding/README.md).
- **Next:** [Lesson l04_5 — Spanner Operational Data and Vector Search](../l04_5_spanner_operational_data_and_vector_search/README.md) (optional operational + cosine vector search lab).

## Official Documentation

- [ADK Data Agent Integration](https://adk.dev/integrations/data-agent/)
- [BigQuery Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Create BigQuery Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
